export interface SessionDto {
  session_id: number;
  student_id: string;
  status: 'active' | 'ended';
  started_at: string;
  ended_at: string | null;
}
