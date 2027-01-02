import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const MAX_WORKERS = 1000;

/** A whole number of workers the API accepts, or undefined. */
export function parseWorkers(text: string): number | undefined {
  if (!/^\d+$/.test(text.trim())) return undefined;
  const count = Number(text);
  return count >= 1 && count <= MAX_WORKERS ? count : undefined;
}

export function WorkerCountField({
  id,
  value,
  onChange,
}: {
  id: string;
  value: string;
  onChange: (value: string) => void;
}) {
  const invalid = value !== "" && parseWorkers(value) === undefined;
  return (
    <div className="space-y-2">
      <Label htmlFor={id}>Number of workers</Label>
      <Input
        id={id}
        type="number"
        inputMode="numeric"
        min={1}
        max={MAX_WORKERS}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        aria-invalid={invalid}
        aria-describedby={`${id}-hint`}
        className="max-w-32"
      />
      <p id={`${id}-hint`} className="text-sm text-muted-foreground">
        {invalid
          ? `Enter a whole number from 1 to ${MAX_WORKERS}.`
          : "You can change this while the work is running."}
      </p>
    </div>
  );
}
