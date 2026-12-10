import { Injectable } from '@nestjs/common';

export const FAULTS = ['none', 'latency', 'errors', 'memory-leak'] as const;
export type Fault = (typeof FAULTS)[number];

@Injectable()
export class ChaosService {
  private fault: Fault = 'none';
  private leak: Buffer[] = [];
  private leakTimer?: NodeJS.Timeout;

  get current(): Fault {
    return this.fault;
  }

  set(fault: Fault): void {
    this.fault = fault;
    clearInterval(this.leakTimer);
    this.leak = [];
    if (fault === 'memory-leak') {
      // ~5 MB/s; with a 256 MB container limit it gets OOM-killed in under a minute
      this.leakTimer = setInterval(
        () => this.leak.push(Buffer.alloc(5 * 1024 * 1024, 1)), // non-zero fill touches every page → real RSS
        1000,
      );
    }
  }

  async apply(): Promise<void> {
    if (this.fault === 'latency') {
      await sleep(2000 + Math.random() * 3000);
    }
    if (this.fault === 'errors' && Math.random() < 0.5) {
      throw new Error('DB connection pool exhausted');
    }
  }
}

export const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));
