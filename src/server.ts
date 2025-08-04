import express from "express";

import cors from "cors";
import { corsConfig } from "./config/cors.config";
import { NODE_ENV, PORT } from "./config/env.config";

const app = express();
app.use(cors(corsConfig));
app.use(express.json());
app.get("/", (req, res) => {
    res.send("Hello, World!");
});
app.listen(PORT, () => {
    console.log(`Server is running in ${NODE_ENV} mode on port ${PORT}`);
});
export default app;