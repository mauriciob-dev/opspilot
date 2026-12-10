import {
  CallHandler,
  ExecutionContext,
  HttpException,
  Injectable,
  NestInterceptor,
} from '@nestjs/common';
import { randomUUID } from 'crypto';
import { Observable, tap } from 'rxjs';
import { ChaosService } from './chaos.service';

export const log = (o: object) =>
  console.log(JSON.stringify({ ts: new Date().toISOString(), ...o }));

@Injectable()
export class LoggingInterceptor implements NestInterceptor {
  constructor(private readonly chaos: ChaosService) {}

  intercept(ctx: ExecutionContext, next: CallHandler): Observable<unknown> {
    const req = ctx.switchToHttp().getRequest();
    const res = ctx.switchToHttp().getResponse();
    const start = Date.now();
    const base = {
      requestId: randomUUID(),
      method: req.method,
      route: req.route?.path ?? req.url,
      version: process.env.APP_VERSION ?? 'dev',
      fault: this.chaos.current,
    };

    return next.handle().pipe(
      tap({
        next: () =>
          log({
            ...base,
            level: 'info',
            status: res.statusCode,
            durationMs: Date.now() - start,
          }),
        error: (err) =>
          log({
            ...base,
            level: 'error',
            status: err instanceof HttpException ? err.getStatus() : 500,
            durationMs: Date.now() - start,
            error: err.message,
          }),
      }),
    );
  }
}
