import express from "express";

import cors from "cors";
import { corsConfig } from "./config/cors.config";
import { envConfig } from "./config/env.config";

const app = express();
app.use(cors(corsConfig));
app.use(express.json());
app.get("/", (req, res) => {
    res.send("Hello, World!");
});
const PORT = envConfig.PORT;
app.listen(PORT, () => {
    console.log(`Server is running in ${envConfig.NODE_ENV} mode on port ${PORT}`);
});
export default app;