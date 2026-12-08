import type { Metadata } from "next";
import Link from "next/link";

import { AuthLayout } from "@/features/auth/auth-layout";
import { SignupForm } from "@/features/auth/signup-form";

export const metadata: Metadata = { title: "Create a teacher account" };

export default function SignupPage() {
  return (
    <AuthLayout
      title="Create a teacher account"
      description="Sign up with your university email. We will email you a code to confirm it is yours."
      footer={
        <>
          <p>
            Already have an account?{" "}
            <Link
              href="/login"
              className="font-medium text-primary underline-offset-4 hover:underline"
            >
              Sign in
            </Link>
          </p>
          <p>
            Officers, chairmen and maintenance staff get their accounts from the
            system administrator.
          </p>
        </>
      }
    >
      <SignupForm />
    </AuthLayout>
  );
}
