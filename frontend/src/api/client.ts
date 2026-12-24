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
export type MemberClaim = Schemas["MemberClaim"];
export type Advice = Schemas["AdviceIn"];
export type Quality = Schemas["QualityOut"];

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

export const correctItem = async (claim_id: string, number: number, amount: number) =>
  unwrap(await api.PATCH("/claims/{claim_id}/items/{number}", { params: { path: { claim_id, number } }, body: { amount } }));

export const sendDecision = async (claim_id: string, body: Decision) =>
  unwrap(await api.POST("/claims/{claim_id}/decision", { params: { path: { claim_id } }, body }));

const claim = (claim_id: string) => ({ params: { path: { claim_id } } });

export const prepareClaim = async (claim_id: string) => unwrap(await api.POST("/claims/{claim_id}/prepare", claim(claim_id)));

export const reopenClaim = async (claim_id: string) => unwrap(await api.POST("/claims/{claim_id}/reopen", claim(claim_id)));

// ---------- Medical adviser ----------

export const listReferrals = async () => unwrap(await api.GET("/referrals"));

export const sendAdvice = async (claim_id: string, body: Advice) =>
  unwrap(await api.POST("/claims/{claim_id}/advice", { ...claim(claim_id), body }));

// ---------- Team lead ----------

export const getQuality = async (source: Quality["source"]) => unwrap(await api.GET("/quality", { params: { query: { source } } }));

export const watchClinic = async (name: string, watched: boolean) =>
  unwrap(await api.PUT("/clinics/{name}/watch", { params: { path: { name } }, body: { watched } }));

// ---------- Member ----------

export const myClaims = async () => unwrap(await api.GET("/member/claims"));

export const myClaim = async (claim_id: string) => unwrap(await api.GET("/member/claims/{claim_id}", claim(claim_id)));

export const writeMessage = async (claim_id: string, text: string) =>
  unwrap(await api.POST("/member/claims/{claim_id}/messages", { ...claim(claim_id), body: { text } }));

export const sendClaim = async (photos: Record<Page, Blob>) =>
  unwrap(
    await api.POST("/member/claims", {
      // The generated type says text, but these are files, sent as a form.
      body: photos as unknown as Record<Page, string>,
      bodySerializer: () => {
        const form = new FormData();
        for (const [page, photo] of Object.entries(photos)) form.append(page, photo, `${page}.jpg`);
        return form;
      },
    }),
  );
