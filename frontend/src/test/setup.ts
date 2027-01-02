import "@testing-library/jest-dom/vitest";

import { cleanup, configure } from "@testing-library/react";
import { afterEach } from "vitest";

// Waits end as soon as the page is right; on a busy computer that can take over a second.
configure({ asyncUtilTimeout: 5_000 });

// Testing Library only auto-cleans when Vitest globals are enabled; they are not here.
afterEach(() => cleanup());
