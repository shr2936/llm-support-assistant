import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, expect, test, vi } from "vitest";
import { DraftView } from "./DraftView";
import { ReviewView } from "./ReviewView";
import { readEvents } from "./sse";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

function streamOf(...chunks: string[]) {
  return new ReadableStream<Uint8Array>({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(new TextEncoder().encode(chunk));
      controller.close();
    },
  });
}

const event = (name: string, data: unknown) => `event: ${name}\ndata: ${JSON.stringify(data)}\n\n`;
const source = { n: 1, id: "a#b", article: "API", section: "Rate limits", text: "120 requests per minute." };

async function submitTicket(stream: string[]) {
  vi.stubGlobal("fetch", vi.fn(async () => new Response(streamOf(...stream))));
  render(<DraftView />);
  const user = userEvent.setup();
  await user.type(screen.getByLabelText("Subject"), "429");
  await user.type(screen.getByLabelText("Message"), "Limit?");
  await user.click(screen.getByRole("button", { name: "Draft reply" }));
  return user;
}

test("events split across network chunks are reassembled", async () => {
  const wire = event("token", { text: "hello" }) + event("done", {});
  const got = [];
  for await (const e of readEvents(streamOf(wire.slice(0, 9), wire.slice(9, 30), wire.slice(30)))) got.push(e);
  expect(got).toEqual([{ event: "token", data: { text: "hello" } }, { event: "done", data: {} }]);
});

test("a streamed citation is clickable and highlights its source; invented ones are flagged", async () => {
  const user = await submitTicket([
    event("sources", { sources: [source] }),
    event("token", { text: "The limit is 120 [1]" }),
    event("token", { text: " and more [5]." }),
    event("done", { abstained: false, invalid_citations: [5] }),
  ]);
  await user.click(await screen.findByRole("button", { name: "Source 1: API, Rate limits" }));
  expect(document.activeElement?.textContent).toContain("120 requests per minute.");
  expect(screen.getByRole("alert").textContent).toContain("5");
  expect(screen.getByTitle("No such source").textContent).toBe("[5]");
});

test("an abstention shows no draft text", async () => {
  await submitTicket([
    event("sources", { sources: [source] }),
    event("token", { text: "NOT_IN_KB" }),
    event("done", { abstained: true, invalid_citations: [] }),
  ]);
  await screen.findByText(/does not cover this/);
  expect(screen.queryByText("NOT_IN_KB")).toBeNull();
});

test("a stream that ends without finishing is reported and the partial text removed", async () => {
  await submitTicket([event("sources", { sources: [] }), event("token", { text: "Partial" })]);
  expect((await screen.findByRole("alert")).textContent).toContain("closed before");
  expect(screen.queryByText("Partial")).toBeNull();
});

test("approve is replaced by save edit once the reviewer changes the text", async () => {
  const draft = { id: 7, subject: "429", body: "Limit?", abstained: false, draft: "120 [1].", sources: [source], invalid_citations: [] };
  const fetchMock = vi.fn(async (_url: string, init?: RequestInit) => Response.json(init ? draft : [draft]));
  vi.stubGlobal("fetch", fetchMock);
  render(<ReviewView />);
  const user = userEvent.setup();
  const save = await screen.findByRole<HTMLButtonElement>("button", { name: "Save edit" });
  expect(save.disabled).toBe(true);
  await user.type(screen.getByLabelText("Reply text (edit before saving)"), " Thanks.");
  expect(screen.getByRole<HTMLButtonElement>("button", { name: "Approve" }).disabled).toBe(true);
  await user.click(save);
  const [url, init] = fetchMock.mock.calls.find(([, i]) => i)!;
  expect(url).toBe("/api/reviews/7");
  expect(JSON.parse(init!.body as string)).toEqual({ decision: "edit", text: "120 [1]. Thanks.", reason: null });
});
