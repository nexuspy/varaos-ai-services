import { Request } from "express";

export interface AuthenticatedRequest extends Request {
    userContext?: {
        userId: string;
        email: string;
    };
}