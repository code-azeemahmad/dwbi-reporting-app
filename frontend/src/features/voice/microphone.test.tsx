import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { FakeRecognition, installFakeSpeech } from "@/test/fake-speech";

import { Microphone } from "./microphone";
import { appendSpoken, newPart } from "./recognition";

const button = (name: string) => screen.getByRole("button", { name });
const hear = (text: string, isFinal?: boolean) =>
  act(() => FakeRecognition.last?.hear(text, isFinal));

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe("Microphone", () => {
  it("passes on finished phrases and shows unfinished ones", async () => {
    installFakeSpeech();
    const onPhrase = vi.fn();
    render(<Microphone label="the description" onPhrase={onPhrase} />);

    await userEvent.click(button("Speak the description"));
    hear("the fan", false);
    expect(screen.getByText("the fan")).toBeVisible();
    expect(screen.getByRole("status")).toHaveTextContent(/^Listening…$/);
    expect(onPhrase).not.toHaveBeenCalled();
    hear("the fan is broken");
    expect(onPhrase).toHaveBeenCalledWith("the fan is broken");

    await userEvent.click(button("Stop speaking the description"));
    expect(FakeRecognition.last?.stop).toHaveBeenCalled();
    expect(button("Speak the description")).toBeVisible();
  });

  it("listens in the chosen language and remembers it", async () => {
    installFakeSpeech();
    const { unmount } = render(<Microphone label="it" onPhrase={vi.fn()} />);
    await userEvent.click(button("Urdu"));
    await userEvent.click(button("Speak it"));
    expect(FakeRecognition.last?.lang).toBe("ur-PK");
    unmount();
    expect(FakeRecognition.last?.abort).toHaveBeenCalled();

    render(<Microphone label="it" onPhrase={vi.fn()} />);
    expect(button("Urdu")).toHaveAttribute("aria-pressed", "true");
  });

  it("explains a blocked microphone, and says nothing about silence", async () => {
    installFakeSpeech();
    render(<Microphone label="it" onPhrase={vi.fn()} />);
    await userEvent.click(button("Speak it"));
    act(() => FakeRecognition.last?.onerror?.({ error: "no-speech" }));
    expect(screen.queryByText(/blocked/)).toBeNull();
    act(() => {
      FakeRecognition.last?.onerror?.({ error: "not-allowed" });
      FakeRecognition.last?.onend?.();
    });
    expect(screen.getByRole("status")).toHaveTextContent("blocked");
  });

  it("delivers a phrase that grows only once", async () => {
    installFakeSpeech();
    const onPhrase = vi.fn();
    render(<Microphone label="it" onPhrase={onPhrase} />);
    await userEvent.click(button("Speak it"));
    for (const text of ["the fan", "the fan", "The fan is broken", "in N4"])
      hear(text);
    expect(onPhrase.mock.calls.flat()).toEqual([
      "the fan",
      "is broken",
      "in N4",
    ]);
  });

  it("stops when it is disabled, and when another one starts", async () => {
    installFakeSpeech();
    const onListening = vi.fn();
    const first = (disabled: boolean) => (
      <>
        <Microphone
          label="one"
          onPhrase={vi.fn()}
          onListening={onListening}
          disabled={disabled}
        />
        <Microphone label="two" onPhrase={vi.fn()} />
      </>
    );
    const { rerender } = render(first(false));
    await userEvent.click(button("Speak one"));
    expect(onListening).toHaveBeenLastCalledWith(true);
    rerender(first(true));
    expect(onListening).toHaveBeenLastCalledWith(false);
    expect(button("Speak one")).toBeDisabled();

    rerender(first(false));
    await userEvent.click(button("Speak one"));
    await userEvent.click(button("Speak two"));
    expect(button("Speak one")).toBeVisible();
    expect(button("Stop speaking two")).toBeVisible();
  });

  it("is absent where the browser cannot recognise speech", () => {
    render(<Microphone label="it" onPhrase={vi.fn()} />);
    expect(screen.queryByRole("button")).toBeNull();
  });
});

it("adds spoken words after the typed ones", () => {
  expect(appendSpoken("", " hello ")).toBe("hello");
  expect(appendSpoken("The fan ", "is broken")).toBe("The fan is broken");
  expect(appendSpoken("The fan", "  ")).toBe("The fan");
});

it("finds what a repeated phrase adds", () => {
  expect(newPart("", "the fan")).toBe("the fan");
  expect(newPart("the fan", "the fan is off")).toBe("is off");
  expect(newPart("the fan", "a tap")).toBe("a tap");
});
