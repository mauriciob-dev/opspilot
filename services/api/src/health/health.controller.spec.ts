import { Logger, ServiceUnavailableException } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import { PG_POOL } from '../db/db.module';
import { HealthController } from './health.controller';

async function controllerWith(query: jest.Mock): Promise<HealthController> {
  const moduleRef = await Test.createTestingModule({
    controllers: [HealthController],
    providers: [{ provide: PG_POOL, useValue: { query } }],
  }).compile();
  return moduleRef.get(HealthController);
}

describe('HealthController', () => {
  beforeAll(() => {
    jest.spyOn(Logger.prototype, 'warn').mockImplementation(() => undefined);
  });

  it('reports ok when the database answers', async () => {
    const controller = await controllerWith(jest.fn().mockResolvedValue({}));
    await expect(controller.check()).resolves.toEqual({
      status: 'ok',
      db: 'up',
    });
  });

  it('returns 503 when the database is unreachable', async () => {
    const controller = await controllerWith(
      jest.fn().mockRejectedValue(new Error('ECONNREFUSED')),
    );
    await expect(controller.check()).rejects.toBeInstanceOf(
      ServiceUnavailableException,
    );
  });
});
