import { Response, NextFunction } from 'express';
import { CustomError } from '../utils/errors/CustomError';
import { AuthenticatedRequest } from '../types/request';

export const validateApiKey = (req: AuthenticatedRequest, res: Response, next: NextFunction) => {
  try {
    const apiKey = req.headers.authorization?.replace('Bearer ', '');
    if (!apiKey || apiKey !== process.env.MICROSERVICE_API_KEY) {
      throw new CustomError('Unauthorized access', 401);
    }

    const userContextHeader = req.headers['user-context'];
    if (userContextHeader) {
      try {
        req.userContext = JSON.parse(userContextHeader as string);
      } catch {
        throw new CustomError('Invalid user context', 400);
      }
    }

    next();
  } catch (error) {
    next(error);
  }
};

export const requireUserContext = (req: AuthenticatedRequest, res: Response, next: NextFunction) => {
  if (!req.userContext?.userId) {
    return next(new CustomError('User context required', 400));
  }
  next();
};
