import {
  CanActivate,
  ExecutionContext,
  Injectable,
  UnauthorizedException,
} from '@nestjs/common';
import { createHash, timingSafeEqual } from 'crypto';

export const CHAOS_TOKEN_HEADER = 'x-chaos-token';

// Hash both sides so timingSafeEqual gets equal-length inputs and the
// comparison doesn't leak the token's length.
const digest = (s: string) => createHash('sha256').update(s).digest();

/**
 * Protects the chaos endpoints. Fails closed: if CHAOS_TOKEN is not set,
 * every request is rejected rather than leaving faults open to anyone.
 */
@Injectable()
export class ChaosTokenGuard implements CanActivate {
  canActivate(ctx: ExecutionContext): boolean {
    const expected = process.env.CHAOS_TOKEN;
    const provided = ctx.switchToHttp().getRequest().headers[
      CHAOS_TOKEN_HEADER
    ];

    if (
      !expected ||
      typeof provided !== 'string' ||
      !timingSafeEqual(digest(provided), digest(expected))
    ) {
      throw new UnauthorizedException();
    }
    return true;
  }
}
