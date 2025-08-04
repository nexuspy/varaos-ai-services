import dotenv from 'dotenv';
// Load environment variables
dotenv.config({ debug: true });

import express, { Request, Response } from "express";
import cors from "cors";
import helmet from 'helmet';

import { corsConfig } from "./config/cors.config";

import { limiter } from "./lib/rate-limiter";

import { PORT } from "./config/env.config";
import { globalErrorHandler } from './middleware/global-error-handler';

const app = express();


// Security and performance middlewares
app.use(helmet());
app.use(cors(corsConfig));

// Body parser middleware
app.use(express.urlencoded({ extended: true }));
app.use(express.json());

// Rate limiting middleware
app.use("/api", limiter);


// Health check
app.get('/api/health', (req: Request, res: Response) => {
  console.log('Health check endpoint hit');
  // Respond with a simple JSON object
  res.json({
    status: 'healthy',
    service: 'varaos-ai-service',
    timestamp: new Date().toISOString()
  });
});

app.use(globalErrorHandler);

app.listen(PORT, () => {
  console.log(`Integration service running on ${PORT}`);
});

export default app;