export interface StudentDto {
  id: number;
  external_id: string | null;
  username: string;
  email: string;
  created_at: string;
}

export interface StudentCreate {
  username: string;
  email: string;
  external_id?: string | null;
}
