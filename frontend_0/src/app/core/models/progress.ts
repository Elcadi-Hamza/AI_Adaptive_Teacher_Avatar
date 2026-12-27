export interface ProgressRead {
  id: number;
  session_ref: string | null;
  skill: string;
  topic: string | null;
  score: number | null;
  mastery_level: string;
  difficulty: string;
  error_type: string | null;
  attempts: number;
  next_difficulty: string | null;
  created_at: string;
}

export interface SkillSummary {
  skill: string;
  topic: string | null;
  last_score: number | null;
  mastery_level: string;
  difficulty: string;
  next_difficulty: string | null;
  attempts: number;
  updated_at: string;
}
