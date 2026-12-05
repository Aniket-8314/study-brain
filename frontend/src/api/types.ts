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

export interface PlanBlock {
  kind: "flashcards" | "cp" | "study";
  title: string;
  minutes: number;
  detail: string;
}

export interface DashboardOut {
  due_flashcards: number;
  streak_days: number;
  cf_rating: number;
  daily_minutes: number;
  goal_cf_rating: number;
  study_style: string;
  exam_dates: Record<string, string>;
  weak_topics: { topic_name: string; weakness: number; attempts: number }[];
  today_plan: PlanBlock[];
}

export interface LibrarySource {
  source: string;
  chunks: number;
  topic_id: number | null;
  summary: string | null;
}

export interface LeetCodeAnalytics {
  username: string;
  ranking: number;
  total_solved: number;
  easy_solved: number;
  medium_solved: number;
  hard_solved: number;
  top_tags: { tag: string; count: number }[];
  recent_problems: {
    id: number;
    external_id: string | null;
    title: string | null;
    difficulty: number | null;
    url: string;
  }[];
}

export interface LeetCodeRec {
  title: string;
  slug: string;
  difficulty: string;
  topic: string;
  reason: string;
  url: string;
}

export interface ToolCallTrace {
  tool: string;
  args: Record<string, unknown>;
  result: Record<string, unknown>;
}

export interface AgentChatOut {
  answer: string;
  tool_calls: ToolCallTrace[];
}

export interface ChatMessageOut {
  id: number;
  role: string;
  content: string;
  tool_calls: ToolCallTrace[] | null;
  created_at: string;
}

export interface BugItem {
  id: number;
  type: "bug" | "snippet";
  title: string | null;
  content: string;
  answer: string | null;
  created_at: string;
}

export interface BugPattern {
  category: string;
  count: number;
}

export interface SessionStatsOut {
  days: number;
  total_minutes: number;
  sessions_count: number;
  streak_days: number;
}

