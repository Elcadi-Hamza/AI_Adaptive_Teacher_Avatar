import { QuizDto } from './quiz';

// export interface BoardAction {
//   type: 'write' | 'highlight' | 'clear' | string;
//   latex: string | null;
// }
export interface BoardAction {
  type: 'write' | 'highlight' | 'clear';
  latex?: string | null;
}

/** One step of the AvatarAction contract (played by the avatar / board). */
// export interface AvatarStep {
//   id: number;
//   speech: string;
//   emotion: string;
//   gesture: string;
//   board_action: BoardAction | null;
// }
export interface AvatarStep {
  id?: number;
  speech: string;
  emotion?: string;
  gesture?: string;
  board_action?: BoardAction | null;
}

export interface ChatEvaluation {
  correct: boolean;
  score: number | null;
  error_type: string | null;
  feedback: string;
  expected_solutions: string[];
  solution_type: string;
  student_values: string[];
}

export interface ChatMath {
  equation_latex: string;
  variable: string;
  equation_type: string;
  solution_type: string;
  solutions: string[];
  solutions_latex: string[];
}

export interface ChatPerception {
  transcript?: string;
  recognized_latex?: string;
  ocr_time_s?: number | null;
}

export interface ChatInput {
  classroomAction?: "generate_exercise";
  message?: string;
  equation?: string;
  studentAnswer?: string;
  questionId?: number;
}

export interface MultimodalInput extends ChatInput {
  image?: Blob;
  audio?: Blob;
}

export interface ChatResponse {
  student_id: string;
  session_id: string | null;
  intent: string;
  steps: AvatarStep[];
  next_action: string | null;
  source: 'p2' | 'local';
  warnings: string[];
  perception: ChatPerception | null;
  math: ChatMath | null;
  evaluation: ChatEvaluation | null;
  progress: Record<string, unknown> | null;
  exercise: QuizDto | null;
  sources: Record<string, unknown>[] | null;
}
