import { Routes } from '@angular/router';

import { sessionGuard } from './core/guards/session.guard';

export const routes: Routes = [
  {
    path: 'students',
    loadComponent: () => import('./pages/students/students').then((m) => m.Students),
  },
  {
    // Everything below needs a student with an open session.
    path: '',
    canActivate: [sessionGuard],
    loadComponent: () => import('./shell/shell').then((m) => m.Shell),
    children: [
      { path: '', pathMatch: 'full', redirectTo: 'learn' },
      {
        path: 'learn',
        data: { title: 'Salle de classe', icon: 'school' },
        loadComponent: () => import('./pages/classroom/classroom').then((m) => m.Classroom),
      },
      {
        path: 'chat',
        redirectTo: 'learn?tab=chat',
        pathMatch: 'full',
      },
      {
        path: 'quiz',
        data: { title: 'Exercices', icon: 'quiz' },
        redirectTo: 'learn?tab=quiz',
        pathMatch: 'full',
      },
      {
        path: 'progress',
        data: { title: 'Ma progression', icon: 'monitoring' },
        redirectTo: 'learn?tab=progress',
        pathMatch: 'full',
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
