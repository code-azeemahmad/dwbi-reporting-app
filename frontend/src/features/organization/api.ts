"use client";

import {
  queryOptions,
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { api } from "@/lib/api-client";
import type { Building, Category, Department, Floor, Room } from "@/types/api";

export const orgKeys = {
  all: ["org"] as const,
  departments: (inactive: boolean) => ["org", "departments", inactive] as const,
  buildings: (deptId: string | undefined, inactive: boolean) =>
    ["org", "buildings", deptId, inactive] as const,
  floors: (buildingId: string | undefined, inactive: boolean) =>
    ["org", "floors", buildingId, inactive] as const,
  rooms: (floorId: string | undefined, inactive: boolean) =>
    ["org", "rooms", floorId, inactive] as const,
  categories: (inactive: boolean) => ["org", "categories", inactive] as const,
};

// Organization data changes rarely, and admin edits invalidate it (useOrgMutation).
const ORG_STALE_TIME = 5 * 60_000;

const floorsQuery = (buildingId: string | undefined, includeInactive = false) =>
  queryOptions({
    queryKey: orgKeys.floors(buildingId, includeInactive),
    queryFn: () =>
      api.get<Floor[]>("/floors", {
        building_id: buildingId,
        include_inactive: includeInactive,
      }),
    enabled: !!buildingId,
    staleTime: ORG_STALE_TIME,
  });

const roomsQuery = (floorId: string | undefined, includeInactive = false) =>
  queryOptions({
    queryKey: orgKeys.rooms(floorId, includeInactive),
    queryFn: () =>
      api.get<Room[]>("/rooms", {
        floor_id: floorId,
        include_inactive: includeInactive,
      }),
    enabled: !!floorId,
    staleTime: ORG_STALE_TIME,
  });

export function useDepartments(includeInactive = false) {
  return useQuery({
    queryKey: orgKeys.departments(includeInactive),
    queryFn: () =>
      api.get<Department[]>("/departments", {
        include_inactive: includeInactive,
      }),
    staleTime: ORG_STALE_TIME,
  });
}

export function useBuildings(
  departmentId: string | undefined,
  includeInactive = false,
) {
  return useQuery({
    queryKey: orgKeys.buildings(departmentId, includeInactive),
    queryFn: () =>
      api.get<Building[]>("/buildings", {
        department_id: departmentId,
        include_inactive: includeInactive,
      }),
    enabled: !!departmentId,
    staleTime: ORG_STALE_TIME,
  });
}

export function useFloors(
  buildingId: string | undefined,
  includeInactive = false,
) {
  return useQuery(floorsQuery(buildingId, includeInactive));
}

export function useRooms(floorId: string | undefined, includeInactive = false) {
  return useQuery(roomsQuery(floorId, includeInactive));
}

/**
 * Load the next location level ahead of the user: the floors of every listed building
 * and the rooms of every listed floor, so picking a building or floor shows its options
 * without waiting. Departments hold few buildings and floors, so this stays small.
 */
export function usePrefetchLocations(
  buildingIds: readonly string[],
  floorIds: readonly string[],
) {
  useQueries({
    queries: [
      ...buildingIds.map((id) => floorsQuery(id)),
      ...floorIds.map((id) => roomsQuery(id)),
    ],
  });
}

export function useCategories(includeInactive = false) {
  return useQuery({
    queryKey: orgKeys.categories(includeInactive),
    queryFn: () =>
      api.get<Category[]>("/categories", { include_inactive: includeInactive }),
    staleTime: ORG_STALE_TIME,
  });
}

type Entity = "departments" | "buildings" | "floors" | "rooms" | "categories";

/** Admin create/update for any organization entity; invalidates all org queries on success. */
export function useOrgMutation<TBody>(entity: Entity) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id?: string; body: TBody }) =>
      id ? api.patch(`/${entity}/${id}`, body) : api.post(`/${entity}`, body),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: orgKeys.all }),
  });
}
