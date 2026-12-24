// Every call to FastAPI lives here. The types come from schema.d.ts, which
// `npm run types` generates from the running server. Never edit that file.
import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

type Schemas = components["schemas"];
export type Claim = Schemas["ClaimOut"];
export type ClaimRow = Schemas["ClaimRow"];
export type Field = Schemas["FieldOut"];
export type Decision = Schemas["DecisionIn"];
export type AuditEvent = Schemas["AuditOut"];
export type Page = Field["page"];

const api = createClient<paths>({ baseUrl: "/api" });

/** The server said no. `message` is written for the assessor to read. */
export class ServerError extends Error {}

function unwrap<T>(result: { data?: T; error?: Schemas["ErrorOut"] }): T {
  if (result.data !== undefined) return result.data;
  throw new ServerError(result.error?.message || "The server did not answer. Is FastAPI running on port 8000?");
}

export const listClaims = async () => unwrap(await api.GET("/claims"));

export const getClaim = async (claim_id: string) =>
  unwrap(await api.GET("/claims/{claim_id}", { params: { path: { claim_id } } }));

export const getAudit = async (claim_id: string) =>
  unwrap(await api.GET("/claims/{claim_id}/audit", { params: { path: { claim_id } } }));

export const confirmField = async (claim_id: string, name: string, value: string) =>
  unwrap(await api.PATCH("/claims/{claim_id}/fields/{name}", { params: { path: { claim_id, name } }, body: { value } }));

export const sendDecision = async (claim_id: string, body: Decision) =>
  unwrap(await api.POST("/claims/{claim_id}/decision", { params: { path: { claim_id } }, body }));
