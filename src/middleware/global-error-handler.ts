import { Request, Response, NextFunction } from "express";
import { CustomError } from "../utils/errors/CustomError";

export const globalErrorHandler = (
  err: unknown,
  req: Request,
  res: Response,
  next: NextFunction
): void => {
  let customError = err;

  if (!(err instanceof CustomError)) {
    customError = new CustomError(
      err instanceof Error ? err.message : "Unknown error",
      500,
      false
    );
  }

  const typedError = customError as CustomError;

  if (typedError.isOperational) {
    console.error("Operational error:", typedError.message);
    res.status(typedError.statusCode).json({
      status: "error",
      statusCode: typedError.statusCode,
      message: typedError.message,
    });
  } else {
    console.error("Programming error:", err);
    res.status(500).json({
      status: "error",
      statusCode: 500,
      message: "Internal server error",
    });
  }
};
