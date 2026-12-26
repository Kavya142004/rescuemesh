import pytest

from app.cli import load_stations
from app.db.models import Station

HEAD = "number,name,x,y,center\n"


def test_own_stations(db, tmp_path):
    file = tmp_path / "stations.csv"
    file.write_text(HEAD + "1,Town hall,0,0,yes\n2,School,250,100,\n")
    load_stations(str(file))
    assert db.get(Station, 1).is_center
    assert (db.get(Station, 2).name, db.get(Station, 2).x) == ("School", 250)
    file.write_text(HEAD + "1,Town hall,0,0,\n")
    with pytest.raises(SystemExit):
        load_stations(str(file))
