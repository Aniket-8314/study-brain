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
