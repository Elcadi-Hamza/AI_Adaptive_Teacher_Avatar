export type Difficulty = 'beginner' | 'intermediate' | 'advanced';

export interface QuizQuestionDto {
  question_id: number;
  position: number;
  equation: string;
  equation_latex: string;
  skill: string;
}

export interface QuizDto {
  quiz_id: number;
  student_id: string | null;
  session_id: string | null;
  topic: string;
  difficulty: Difficulty;
  questions: QuizQuestionDto[];
}

export interface QuizGenerateOptions {
  topic?: string;
  difficulty?: Difficulty;
  numQuestions?: number;
}

export interface QuizAnswer {
  question_id: number;
  answer: string;
}

export interface QuestionResult {
  question_id: number;
  equation: string;
  equation_latex: string;
  skill: string;
  student_answer: string;
  correct: boolean;
  score: number | null;
  error_type: string | null;
  feedback: string;
  expected_solutions: string[];
  attempt_number: number;
}

export interface QuizSubmitResponse {
  quiz_id: number;
  total_questions: number;
  answered: number;
  correct_count: number;
  score: number | null;
  next_difficulty: Difficulty;
  progress_recorded: number;
  results: QuestionResult[];
}
