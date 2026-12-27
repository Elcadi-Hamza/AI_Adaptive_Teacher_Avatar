import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';

import { Session } from '../services/session';

/** Pages that need a student and an open session. */
export const sessionGuard: CanActivateFn = () => {
  const session = inject(Session);
  return session.active() ? true : inject(Router).createUrlTree(['/students']);
};
