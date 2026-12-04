import { validateEnv } from './env.schema';

const DATABASE_URL = 'postgres://u:p@localhost:5442/opspilot';

describe('validateEnv', () => {
  it('applies defaults and coerces PORT', () => {
    expect(validateEnv({ DATABASE_URL, PORT: '8080' })).toEqual({
      NODE_ENV: 'development',
      PORT: 8080,
      DATABASE_URL,
    });
  });

  it('drops variables outside the schema', () => {
    expect(validateEnv({ DATABASE_URL, HOME: '/root' })).not.toHaveProperty(
      'HOME',
    );
  });

  it('fails when DATABASE_URL is missing', () => {
    expect(() => validateEnv({})).toThrow(/DATABASE_URL/);
  });

  it('rejects a non-postgres DATABASE_URL', () => {
    expect(() => validateEnv({ DATABASE_URL: 'mysql://u:p@h/db' })).toThrow(
      /DATABASE_URL/,
    );
  });

  it('rejects an out-of-range PORT', () => {
    expect(() => validateEnv({ DATABASE_URL, PORT: '70000' })).toThrow(/PORT/);
  });
});
