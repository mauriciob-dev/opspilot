import { NestFactory } from '@nestjs/core';
import { AppModule } from './app.module';
import { log } from './logging.interceptor';

async function bootstrap() {
  const app = await NestFactory.create(AppModule, { logger: false });
  await app.listen(3000);
  log({
    level: 'info',
    msg: 'started',
    version: process.env.APP_VERSION ?? 'dev',
  });
}
bootstrap();
