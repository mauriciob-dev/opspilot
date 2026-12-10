import { INestApplication } from '@nestjs/common';
import { Test } from '@nestjs/testing';
import * as request from 'supertest';
import { AppModule } from './app.module';
import { CHAOS_TOKEN_HEADER } from './chaos-token.guard';

describe('POST /chaos/:fault token check', () => {
  let app: INestApplication;
  const original = process.env.CHAOS_TOKEN;

  beforeAll(async () => {
    jest.spyOn(console, 'log').mockImplementation(() => undefined);
    const moduleRef = await Test.createTestingModule({
      imports: [AppModule],
    }).compile();
    app = moduleRef.createNestApplication();
    await app.init();
  });

  afterAll(async () => {
    await app.close();
    process.env.CHAOS_TOKEN = original;
    jest.restoreAllMocks();
  });

  beforeEach(() => {
    process.env.CHAOS_TOKEN = 'secret-token';
  });

  it('accepts the correct token', () =>
    request(app.getHttpServer())
      .post('/chaos/none')
      .set(CHAOS_TOKEN_HEADER, 'secret-token')
      .expect(201, { fault: 'none' }));

  it('rejects a missing token', () =>
    request(app.getHttpServer()).post('/chaos/latency').expect(401));

  it('rejects a wrong token', () =>
    request(app.getHttpServer())
      .post('/chaos/latency')
      .set(CHAOS_TOKEN_HEADER, 'nope')
      .expect(401));

  it('fails closed when CHAOS_TOKEN is not configured', () => {
    delete process.env.CHAOS_TOKEN;
    return request(app.getHttpServer())
      .post('/chaos/latency')
      .set(CHAOS_TOKEN_HEADER, '')
      .expect(401);
  });

  it('checks the token before validating the fault name', () =>
    request(app.getHttpServer()).post('/chaos/bogus').expect(401));

  it('leaves /health public', () =>
    request(app.getHttpServer()).get('/health').expect(200));
});
