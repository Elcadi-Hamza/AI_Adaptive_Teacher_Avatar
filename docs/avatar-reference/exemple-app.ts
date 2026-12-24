import { Component, signal } from '@angular/core';
import { AvatarComponent } from './avatar/avatar.component';

@Component({
  selector: 'app-root',
  imports: [AvatarComponent],
  template: `
    @defer (on immediate) {
      <app-avatar #avatar (boardAction)="board.set($any($event))" />
      <button (click)="avatar.play({ speech: 'Bonjour, bravo pour votre travail.', emotion: 'happy', gesture: 'bravo', board_action: 'Exercice 1' }).then(done)">Tester</button>
    }
    <p id="board">{{ board() }}</p><p id="state">{{ state() }}</p>`,
})
export class App {
  board = signal('');
  state = signal('');
  done = () => this.state.set('fini');
}
