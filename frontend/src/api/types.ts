export interface NoteChunk {
  id: number;
  title: string | null;
  content: string;
  source: string | null;
  page: number | null;
  topic_id: number | null;
  score: number | null;
}

export interface NoteUploadOut {
  filename: string;
  chunks_created: number;
  topic_id: number | null;
}

export interface NoteAskOut {
  answer: string;
  citations: NoteChunk[];
}

export interface Flashcard {
  id: number;
  front: string;
  back: string;
  topic_id: number | null;
  ease: number;
  interval_days: number;
  repetitions: number;
  due_at: string;
}

export interface FlashcardGradeOut {
  item_id: number;
  ease: number;
  interval_days: number;
  repetitions: number;
  due_at: string;
}

export interface CPSyncOut {
  handle: string;
  rating: number;
  submissions_added: number;
  problems_upserted: number;
}

export interface TopicWeakness {
  topic_id: number;
  topic_name: string;
  domain: string;
  weakness: number;
  attempts: number;
  failures: number;
}

export interface HeatmapRow {
  topic_name: string;
  weakness: number;
  weeks: number[];
}

export interface CPWeaknessOut {
  rating: number;
  topics: TopicWeakness[];
  heatmap: HeatmapRow[];
}

export interface CPProblem {
  id: number;
  external_id: string | null;
  title: string | null;
  difficulty: number | null;
  url: string;
  topic: string | null;
  score: number | null;
}

