export interface Source {
  n: number;
  id: string;
  article: string;
  section: string;
  text: string;
}

export interface Health {
  provider_label: string;
  is_llm: boolean;
  chunks: number;
}

export type Decision = "approve" | "edit" | "reject";

export interface Draft {
  id: number;
  created_at: string;
  subject: string;
  body: string;
  abstained: boolean;
  draft: string;
  sources: Source[];
  invalid_citations: number[];
}

export interface Metrics {
  total: number;
  pending: number;
  abstained: number;
  abstentions_confirmed: number;
  abstentions_reviewed: number;
  reviewed_drafts: number;
  outcomes: { approved: number; edited: number; rejected: number };
  mean_edit_change: number | null;
  reasons: Record<string, number>;
  cited_articles: Record<string, number>;
}
