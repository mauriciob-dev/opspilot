import {
  BadRequestException,
  Controller,
  Get,
  Param,
  Post,
  UseGuards,
} from '@nestjs/common';
import { ChaosTokenGuard } from './chaos-token.guard';
import { ChaosService, Fault, FAULTS, sleep } from './chaos.service';

@Controller()
export class AppController {
  constructor(private readonly chaos: ChaosService) {}

  @Get('health')
  health() {
    const { rss, heapUsed } = process.memoryUsage();
    return {
      ok: true,
      version: process.env.APP_VERSION ?? 'dev',
      rssMb: Math.round(rss / 1024 / 1024),
      heapUsedMb: Math.round(heapUsed / 1024 / 1024),
    };
  }

  @Get('orders')
  async orders() {
    await this.chaos.apply();
    await sleep(50 + Math.random() * 100); // normal "DB" latency
    return [{ id: 1, total: 42 }];
  }

  @Post('chaos/:fault')
  @UseGuards(ChaosTokenGuard)
  setFault(@Param('fault') fault: string) {
    if (!FAULTS.includes(fault as Fault)) {
      throw new BadRequestException(
        `fault must be one of: ${FAULTS.join(', ')}`,
      );
    }
    this.chaos.set(fault as Fault);
    return { fault };
  }
}
