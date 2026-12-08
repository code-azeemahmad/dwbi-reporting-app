"use client";

import { PageHeader } from "@/components/shared/page-header";
import {
  ChangePasswordCard,
  SessionsCard,
} from "@/features/auth/account-settings";

export default function AccountPage() {
  return (
    <>
      <PageHeader
        title="Account and security"
        description="Your password and the devices signed in to your account."
        breadcrumbs={[
          { label: "Dashboard", href: "/dashboard" },
          { label: "Account" },
        ]}
      />
      <div className="grid items-start gap-4 xl:grid-cols-2">
        <SessionsCard />
        <ChangePasswordCard />
      </div>
    </>
  );
}
