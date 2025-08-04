import { NODE_ENV } from "./env.config";

const allowedOrigins = ["https://www.varaos.com", "https://varaos.com", "https://api.varaos.com", "https://www.app.varaos.com", "https://app.varaos.com"];

export const corsConfig = {
    origin: (origin: string | undefined, callback: (err: Error | null, allow?: boolean) => void) => {
        if (!origin) {
            // allow REST requests with no origin (e.g., curl, mobile apps)
            callback(null, true);
            return;
        }
        if (NODE_ENV === 'development') {
            // allow all origins in dev
            callback(null, true);
        } else if (allowedOrigins.includes(origin)) {
            // allow if origin is in whitelist
            callback(null, true);
        } else {
            callback(new Error('Not allowed by CORS'));
        }
    },
    methods: ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
    allowedHeaders: ['Content-Type', 'Authorization', 'User-Context'],
    credentials: true,
};

