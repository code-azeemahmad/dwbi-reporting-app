"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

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

export function useDepartments(includeInactive = false) {
  return useQuery({
    queryKey: orgKeys.departments(includeInactive),
    queryFn: () =>
      api.get<Department[]>("/departments", {
        include_inactive: includeInactive,
      }),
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
  });
}

export function useFloors(
  buildingId: string | undefined,
  includeInactive = false,
) {
  return useQuery({
    queryKey: orgKeys.floors(buildingId, includeInactive),
    queryFn: () =>
      api.get<Floor[]>("/floors", {
        building_id: buildingId,
        include_inactive: includeInactive,
      }),
    enabled: !!buildingId,
  });
}

export function useRooms(floorId: string | undefined, includeInactive = false) {
  return useQuery({
    queryKey: orgKeys.rooms(floorId, includeInactive),
    queryFn: () =>
      api.get<Room[]>("/rooms", {
        floor_id: floorId,
        include_inactive: includeInactive,
      }),
    enabled: !!floorId,
  });
}

export function useCategories(includeInactive = false) {
  return useQuery({
    queryKey: orgKeys.categories(includeInactive),
    queryFn: () =>
      api.get<Category[]>("/categories", { include_inactive: includeInactive }),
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
