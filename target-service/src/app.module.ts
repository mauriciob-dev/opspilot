import { Module } from '@nestjs/common';
import { APP_INTERCEPTOR } from '@nestjs/core';
import { AppController } from './app.controller';
import { ChaosService } from './chaos.service';
import { LoggingInterceptor } from './logging.interceptor';

@Module({
  controllers: [AppController],
  providers: [
    ChaosService,
    { provide: APP_INTERCEPTOR, useClass: LoggingInterceptor },
  ],
})
export class AppModule {}
