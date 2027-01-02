"use client";

import { useEffect } from "react";
import { useWatch, type UseFormReturn } from "react-hook-form";

import { Label } from "@/components/ui/label";
import { NativeSelect } from "@/components/ui/native-select";
import {
  useBuildings,
  useFloors,
  usePrefetchLocations,
  useRooms,
} from "@/features/organization/api";

import type { IssueFormValues } from "./issue-form-schema";

function FieldError({ id, message }: { id: string; message?: string }) {
  if (!message) return null;
  return (
    <p id={id} className="text-sm text-destructive">
      {message}
    </p>
  );
}

/** Department → building → floor → room selectors; changing a level resets the levels below it. */
export function LocationFields({
  form,
  departments,
  optional,
}: {
  form: UseFormReturn<IssueFormValues>;
  departments: { id: string; name: string }[];
  optional: boolean;
}) {
  const { register, setValue, getValues, formState, control } = form;
  const [departmentId, buildingId, floorId] = useWatch({
    control,
    name: ["department_id", "building_id", "floor_id"],
  });
  const buildings = useBuildings(departmentId || undefined);
  const floors = useFloors(buildingId || undefined);
  const rooms = useRooms(floorId || undefined);
  usePrefetchLocations(
    buildings.data?.map((b) => b.id) ?? [],
    floors.data?.map((f) => f.id) ?? [],
  );
  // A list shows a value only once it holds the matching option. When a place is filled in
  // from a spoken report, the options arrive later than the value.
  useEffect(() => {
    for (const field of ["building_id", "floor_id", "room_id"] as const)
      setValue(field, getValues(field));
  }, [buildings.data, floors.data, rooms.data, getValues, setValue]);
  const errors = formState.errors;
  const reset = (...fields: ("building_id" | "floor_id" | "room_id")[]) =>
    fields.forEach((f) => setValue(f, "", { shouldValidate: false }));
  const suffix = optional ? " (optional)" : "";

  return (
    <div className="grid gap-4 sm:grid-cols-2">
      <div className="space-y-2">
        <Label htmlFor="department_id">Department</Label>
        <NativeSelect
          id="department_id"
          aria-invalid={!!errors.department_id}
          aria-describedby="department_id-error"
          {...register("department_id", {
            onChange: () => reset("building_id", "floor_id", "room_id"),
          })}
        >
          <option value="">Select department</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name}
            </option>
          ))}
        </NativeSelect>
        <FieldError
          id="department_id-error"
          message={errors.department_id?.message}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="building_id">Building{suffix}</Label>
        <NativeSelect
          id="building_id"
          disabled={!departmentId || buildings.isPending}
          aria-invalid={!!errors.building_id}
          aria-describedby="building_id-error"
          {...register("building_id", {
            onChange: () => reset("floor_id", "room_id"),
          })}
        >
          <option value="">
            {buildings.isFetching ? "Loading…" : "Select building"}
          </option>
          {buildings.data?.map((b) => (
            <option key={b.id} value={b.id}>
              {b.name}
            </option>
          ))}
        </NativeSelect>
        <FieldError
          id="building_id-error"
          message={errors.building_id?.message}
        />
      </div>
      <div className="space-y-2">
        <Label htmlFor="floor_id">Floor{suffix}</Label>
        <NativeSelect
          id="floor_id"
          disabled={!buildingId || floors.isPending}
          aria-invalid={!!errors.floor_id}
          aria-describedby="floor_id-error"
          {...register("floor_id", { onChange: () => reset("room_id") })}
        >
          <option value="">
            {floors.isFetching ? "Loading…" : "Select floor"}
          </option>
          {floors.data?.map((f) => (
            <option key={f.id} value={f.id}>
              {f.name}
            </option>
          ))}
        </NativeSelect>
        <FieldError id="floor_id-error" message={errors.floor_id?.message} />
      </div>
      <div className="space-y-2">
        <Label htmlFor="room_id">Room (optional)</Label>
        <NativeSelect
          id="room_id"
          disabled={!floorId || rooms.isPending}
          {...register("room_id")}
        >
          <option value="">
            {rooms.isFetching ? "Loading…" : "No specific room"}
          </option>
          {rooms.data?.map((r) => (
            <option key={r.id} value={r.id}>
              {r.room_number}
              {r.room_name ? ` — ${r.room_name}` : ""}
            </option>
          ))}
        </NativeSelect>
      </div>
    </div>
  );
}
