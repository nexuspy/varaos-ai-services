import { envConfig } from './env.config';

const allowedOrigins = ["https://www.varaos.com", "https://varaos.com", "https://api.varaos.com", "https://www.app.varaos.com", "https://app.varaos.com"];

export const corsConfig = {
    origin: envConfig.NODE_ENV === 'development' ? '*' : allowedOrigins,
    methods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'Authorization'],
    credentials: true,
};
