import { useQuery } from "@tanstack/react-query";
import { api } from "./api";
import type { Network } from "./mesh";

/** The state of all stations. With live it is loaded every second. */
export function useNetwork(live = false) {
  return useQuery({
    queryKey: ["network"],
    queryFn: () => api.get<Network>("/network"),
    refetchInterval: live ? 1000 : false,
  });
}
