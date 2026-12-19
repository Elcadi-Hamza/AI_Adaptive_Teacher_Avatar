export interface Student {
  id: number;
  username: string;
  email: string;
  created_at: string;
}

export interface StudentCreate {
  username: string;
  email: string;
}