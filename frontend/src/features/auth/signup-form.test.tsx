import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeAll, describe, expect, it, vi } from "vitest";

import { SignupForm } from "./signup-form";

const { signup, STAFF_DEPARTMENTS } = vi.hoisted(() => ({
  signup: vi.fn(),
  STAFF_DEPARTMENTS: [
    { id: "civ", name: "Civil Engineering Department" },
    { id: "phy", name: "Physics Department" },
  ],
}));

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("./api", () => {
  const idle = { mutate: vi.fn(), reset: vi.fn(), isError: false };
  return {
    useSignup: () => ({ ...idle, mutate: signup }),
    useResendSignupCode: () => idle,
    useVerifySignup: () => idle,
    useSignupDepartments: (email: string) => ({
      isFetching: false,
      isError: false,
      data: !email.includes("@")
        ? undefined
        : email.endsWith("@staff.example")
          ? STAFF_DEPARTMENTS
          : [],
    }),
  };
});

// jsdom has neither of these; cmdk uses both.
beforeAll(() => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      unobserve() {}
      disconnect() {}
    },
  );
  Element.prototype.scrollIntoView = vi.fn();
});

describe("SignupForm", () => {
  it("drops the chosen department when the new email is not accepted there", async () => {
    const user = userEvent.setup({ delay: null });
    const fill = (label: string, value: string) =>
      fireEvent.change(screen.getByLabelText(label), { target: { value } });
    render(<SignupForm />);
    fill("Full name", "A Teacher");
    fill("University email", "a@staff.example");
    const department = screen.getByRole("combobox", { name: "Department" });
    await waitFor(() => expect(department).toBeEnabled());
    await user.click(department);
    await user.click(screen.getByRole("option", { name: /Physics/ }));
    expect(department).toHaveTextContent("Physics Department");

    fill("University email", "a@other.example");
    await waitFor(() => expect(department).toBeDisabled());
    fill("Password", "long-enough-password");
    fill("Confirm password", "long-enough-password");
    await user.click(
      screen.getByRole("button", { name: "Send verification code" }),
    );

    await waitFor(() =>
      expect(department).toHaveAccessibleDescription(/Choose your department/),
    );
    expect(signup).not.toHaveBeenCalled();
  });
});
