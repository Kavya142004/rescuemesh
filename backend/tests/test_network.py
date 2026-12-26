"""These tests start the real C programs, with checks for wrong memory access."""

import ctypes
import random
import socket
import subprocess
import time

import pytest

from app.network.mesh import Mesh
from app.network.radio import chance, signal_strength
from tests.conftest import MESH, wait_for

# 1 - 2 - 3 - 4 in a line with another way over 5 - 6. The distance decides who hears whom.
PLACES = {1: (0, 0), 2: (300, 0), 3: (600, 0), 4: (900, 0), 5: (300, 280), 6: (600, 280)}


@pytest.fixture(scope="session")
def seal(tmp_path_factory):
    """The signature function of the C program, so a test can also sign packets."""
    library = tmp_path_factory.mktemp("seal") / "seal.so"
    subprocess.run(["cc", "-shared", "-fPIC", "-o", library, MESH / "seal.c"], check=True)
    siphash = ctypes.CDLL(str(library)).siphash
    siphash.restype = ctypes.c_uint64
    siphash.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p]

    def add_seal(packet: bytes, key: bytes, counter: int) -> bytes:
        packet += counter.to_bytes(4)
        return packet + siphash(packet, len(packet), key).to_bytes(8)

    return add_seal


@pytest.fixture
def town(program):
    events = []
    mesh = Mesh(program, PLACES, lambda *event: events.append(event))
    mesh.events = events
    for a in PLACES:  # no luck in the tests: near stations always hear each other, others never
        for b in PLACES:
            near = abs(PLACES[a][0] - PLACES[b][0]) + abs(PLACES[a][1] - PLACES[b][1]) <= 300
            mesh.radio.chances[a, b] = 1.0 if near else 0.0
    for number in PLACES:
        mesh.switch_on(number)
    assert mesh.wait_until_healed(15)
    yield mesh
    alive = [mesh.is_on(n) for n in mesh.processes]
    mesh.close()
    assert all(alive), "a station program crashed"


def test_routing_in_c():
    subprocess.run(["make", "-s", "-C", MESH, "test"], check=True)


def test_radio_gets_weaker_with_the_distance():
    chances = [chance(signal_strength((0, 0), (d, 0), 0)) for d in (100, 400, 600, 800)]
    assert chances[0] > 0.99 and chances[1] > 0.99
    assert 0.3 < chances[2] < 0.7
    assert chances[3] < 0.05


def test_message_and_receipt(town):
    assert town.write(7, 1, 4, 1, "Hilfe für 3 Personen / मदद")
    assert wait_for(lambda: len(town.events) == 2)
    delivered, receipt = town.events
    assert delivered[:4] == ("D", 7, 4, 1)
    # On a busy computer a station can answer late. Then the longer way is right for a moment.
    assert delivered[4] in ([1, 2, 3], [1, 2, 5, 6, 3])
    assert delivered[5] == "Hilfe für 3 Personen / मदद"
    assert receipt[:4] == ("R", 7, 1, 4)


def test_network_repairs_itself(town):
    assert wait_for(lambda: town.way(1, 4) == [1, 2, 3, 4])
    town.switch_off(3)
    town.write(1, 1, 4, 1, "sent before anybody knows that 3 is dead")
    assert wait_for(lambda: town.groups() and town.way(1, 2) and not town.way(1, 4))
    # 4 is cut off now. Station 6 is not near to 4 in this town, so the message has to wait.
    assert sorted(map(len, town.groups())) == [1, 4]
    time.sleep(1)
    assert town.events == []
    town.switch_on(3)
    assert wait_for(lambda: len(town.events) == 2, 25)
    assert town.wait_until_healed(15)


def test_other_way_around_a_dead_station(town):
    town.switch_off(2)  # 1 has only 2 as neighbour, so take the way from 5 to 3
    assert town.wait_until_healed(15)
    assert town.way(5, 3) == [5, 6, 3]
    town.write(2, 5, 4, 2, "around the hole")
    assert wait_for(lambda: len(town.events) == 2)
    assert town.events[0][4] == [5, 6, 3]


def test_important_messages_first(town):
    for a, b in ((3, 4), (4, 3)):
        town.radio.chances[a, b] = 0.0  # the last link is closed, so the messages collect
    assert wait_for(lambda: not town.way(3, 4))
    for number in range(20, 26):
        town.write(number, 3, 4, 3, "not urgent")
    town.write(99, 3, 4, 1, "life in danger")
    time.sleep(0.5)
    for a, b in ((3, 4), (4, 3)):
        town.radio.chances[a, b] = 1.0
    assert wait_for(lambda: sum(event[0] == "D" for event in town.events) == 7, 25)
    assert next(event[1] for event in town.events) == 99


def test_lost_packets(town):
    for pair, value in town.radio.chances.items():
        town.radio.chances[pair] = 0.7 * value  # every third packet is lost
    for number in range(1, 11):
        town.write(number, 1, 4, 2, "bad weather")
    assert wait_for(lambda: len(town.events) == 20, 60)
    assert sorted(event[1] for event in town.events if event[0] == "D") == list(range(1, 11))


def test_weak_battery_is_spared(town):
    town.set_battery(6, 10)
    assert wait_for(lambda: town.way(5, 3) == [5, 2, 3], 15)
    town.set_battery(6, 100)
    town.set_battery(2, 15)
    assert wait_for(lambda: town.way(5, 3) == [5, 6, 3], 15)
    assert town.way(1, 4)  # 2 is the only way for station 1, so it is still used


def test_forged_and_repeated_packets(town, seal):
    """Somebody near station 2 wants to tell it that station 3 knows station 1."""
    lie = b"L\x03\x03" + (2**32 - 9).to_bytes(4) + bytes([1, 10, 2, 10])
    address = town.radio.addresses[2]
    town.radio.send(lie, address)
    town.radio.send(lie + (2**32 - 9).to_bytes(4) + bytes(8), address)
    town.radio.send(seal(lie, bytes(16), 2**32 - 9), address)  # signed with a wrong key
    time.sleep(6)  # the links are told again every 5 seconds
    assert town.way(2, 4) == [2, 3, 4]

    key = bytes.fromhex(town.environment["MESH_KEY"])
    old = seal(
        b"M\x03\x02" + bytes([0, 0, 0, 50, 3, 1, 1, 0, 0, 0]) + bytes(16) + b"all is well", key, 7
    )
    town.radio.send(old, address)  # the right key, but recorded long ago
    time.sleep(1)
    assert town.events == []


def test_station_with_a_wrong_key_is_ignored(town):
    town.radio.positions[7] = (0, 300)
    for number in PLACES:
        town.radio.chances[7, number] = town.radio.chances[number, 7] = 1.0
    town.environment = {"MESH_KEY": "0" * 32}
    town.switch_on(7)
    assert wait_for(lambda: 7 in town.states())
    time.sleep(3)
    assert town.states()[7].links == {} and all(
        7 not in state.links for state in town.states().values()
    )
    del town.radio.positions[7]


def test_random_bytes_do_no_harm(town, seal):
    luck = random.Random(3)
    key = bytes.fromhex(town.environment["MESH_KEY"])
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
        for count in range(3000):
            kind = luck.choice(b"HLMGWX")
            packet = bytes([kind, luck.randrange(256)]) + luck.randbytes(luck.randrange(480))
            if (
                luck.random() < 0.7
            ):  # with a correct signature the bytes get further into the program
                packet = seal(packet, key, 2**32 - 4000 + count)
            for address in list(town.radio.addresses.values()):
                town.radio.send(
                    packet if luck.random() < 0.8 else packet[: luck.randrange(1, 480)], address
                )
            sender.sendto(packet, ("127.0.0.1", town.radio.port))
    time.sleep(1)
    assert all(town.is_on(number) for number in PLACES)


def test_wrong_start(program):
    for key, text in (("0" * 32, "usage"), ("too short", "MESH_KEY")):
        start = {"capture_output": True, "text": True, "env": {"MESH_KEY": key}, "check": False}
        result = subprocess.run([program, "99", "1"], **start)
        assert result.returncode == 1 and text in result.stderr
