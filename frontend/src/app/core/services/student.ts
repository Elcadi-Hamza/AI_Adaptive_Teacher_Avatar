import { Service, inject } from '@angular/core';

import { StudentCreate, StudentDto } from '../models/student';
import { Api } from './api';

@Service()
export class Student {
  private readonly api = inject(Api);

  // Backend routes end with "/" - without it FastAPI answers with a redirect.
  list(): Promise<StudentDto[]> {
    return this.api.get<StudentDto[]>('/students/');
  }

  get(id: number): Promise<StudentDto> {
    return this.api.get<StudentDto>(`/students/${id}`);
  }

  create(body: StudentCreate): Promise<StudentDto> {
    return this.api.post<StudentDto>('/students/', body);
  }
}
