"use client";

import { useRef, useState } from "react";

import { PageHeader } from "@/components/shared/page-header";
import { EntityColumn } from "@/features/admin/entity-column";
import {
  useBuildings,
  useDepartments,
  useFloors,
  useOrgMutation,
  useRooms,
} from "@/features/organization/api";

// Less than this much of a column on screen does not show that it changed.
const MIN_VISIBLE_PX = 160;

/** Where the columns are stacked (phones), a choice fills one that is out of sight. */
function bringIntoView(column: HTMLElement | null) {
  if (!column || window.matchMedia("(width >= 64rem)").matches) return;
  const { top } = column.getBoundingClientRect();
  if (top >= 0 && top < window.innerHeight - MIN_VISIBLE_PX) return;
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  column.scrollIntoView({ behavior: calm ? "auto" : "smooth", block: "start" });
}

export default function OrganizationPage() {
  const [deptId, setDeptId] = useState<string>();
  const [buildingId, setBuildingId] = useState<string>();
  const [floorId, setFloorId] = useState<string>();
  const buildingsColumn = useRef<HTMLDivElement>(null);
  const floorsColumn = useRef<HTMLDivElement>(null);
  const roomsColumn = useRef<HTMLDivElement>(null);
  const departments = useDepartments(true);
  const buildings = useBuildings(deptId, true);
  const floors = useFloors(buildingId, true);
  const rooms = useRooms(floorId, true);
  const saveDept = useOrgMutation("departments");
  const saveBuilding = useOrgMutation("buildings");
  const saveFloor = useOrgMutation("floors");
  const saveRoom = useOrgMutation("rooms");

  return (
    <>
      <PageHeader
        title="Organization structure"
        description="Departments contain buildings, buildings contain floors, floors contain rooms. Pick one to see what is inside. Deactivate instead of deleting so history stays intact."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "Organization" },
        ]}
      />
      <div className="grid items-start gap-4 lg:grid-cols-2 2xl:grid-cols-4">
        <EntityColumn
          title="Departments"
          items={departments.data?.map((d) => ({
            id: d.id,
            label: d.name,
            sublabel: d.email_domains.length
              ? `${d.code} · sign-up: ${d.email_domains.join(", ")}`
              : d.code,
            is_active: d.is_active,
            values: {
              name: d.name,
              code: d.code,
              email_domains: d.email_domains.join(", "),
            },
          }))}
          isPending={departments.isPending}
          error={departments.error}
          selectedId={deptId}
          onSelect={(id) => {
            setDeptId(id);
            setBuildingId(undefined);
            setFloorId(undefined);
            bringIntoView(buildingsColumn.current);
          }}
          fields={[
            { name: "name", label: "Department name", required: true },
            { name: "code", label: "Code (e.g. CSE)", required: true },
            {
              name: "email_domains",
              label: "Teacher sign-up email domains",
              type: "list",
              hint: "e.g. uet.edu.pk. Teachers with these emails can create an account after verifying it. Leave empty to close sign-up.",
            },
          ]}
          save={saveDept.mutateAsync}
        />
        <div ref={buildingsColumn} className="min-w-0 scroll-mt-18">
          <EntityColumn
            title="Buildings"
            disabledReason={
              deptId ? undefined : "Select a department to see its buildings"
            }
            items={buildings.data?.map((b) => ({
              id: b.id,
              label: b.name,
              sublabel: b.address ?? undefined,
              is_active: b.is_active,
              values: { name: b.name, address: b.address ?? "" },
            }))}
            isPending={buildings.isPending}
            error={buildings.error}
            selectedId={buildingId}
            onSelect={(id) => {
              setBuildingId(id);
              setFloorId(undefined);
              bringIntoView(floorsColumn.current);
            }}
            fields={[
              { name: "name", label: "Building name", required: true },
              { name: "address", label: "Address (optional)" },
            ]}
            parentBody={{ department_id: deptId }}
            save={saveBuilding.mutateAsync}
          />
        </div>
        <div ref={floorsColumn} className="min-w-0 scroll-mt-18">
          <EntityColumn
            title="Floors"
            disabledReason={
              buildingId ? undefined : "Select a building to see its floors"
            }
            items={floors.data?.map((f) => ({
              id: f.id,
              label: f.name,
              sublabel: `Level ${f.floor_number}`,
              is_active: f.is_active,
              values: { name: f.name, floor_number: String(f.floor_number) },
            }))}
            isPending={floors.isPending}
            error={floors.error}
            selectedId={floorId}
            onSelect={(id) => {
              setFloorId(id);
              bringIntoView(roomsColumn.current);
            }}
            fields={[
              { name: "name", label: "Floor name", required: true },
              {
                name: "floor_number",
                label: "Level number",
                type: "number",
                required: true,
              },
            ]}
            parentBody={{ building_id: buildingId }}
            save={saveFloor.mutateAsync}
          />
        </div>
        <div ref={roomsColumn} className="min-w-0 scroll-mt-18">
          <EntityColumn
            title="Rooms"
            disabledReason={
              floorId ? undefined : "Select a floor to see its rooms"
            }
            items={rooms.data?.map((r) => ({
              id: r.id,
              label: r.room_number,
              sublabel: r.room_name ?? undefined,
              is_active: r.is_active,
              values: {
                room_number: r.room_number,
                room_name: r.room_name ?? "",
              },
            }))}
            isPending={rooms.isPending}
            error={rooms.error}
            fields={[
              { name: "room_number", label: "Room number", required: true },
              { name: "room_name", label: "Room name (optional)" },
            ]}
            parentBody={{ floor_id: floorId }}
            save={saveRoom.mutateAsync}
          />
        </div>
      </div>
    </>
  );
}
