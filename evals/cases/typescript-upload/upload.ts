import { exec } from "child_process";
import express from "express";

const app = express();
app.use(express.json());

app.post("/thumbnail", (req, res) => {
  const file = req.body.file;
  exec(`convert uploads/${file} -resize 200x200 thumbs/${file}`, (err) => {
    if (err) res.status(500).send("failed");
  });
  res.send("ok");
});

app.get("/greet", (req, res) => {
  const limit = Number(req.query.limit) || 10;
  res.send(`<h1>Hello ${req.query.name}</h1><p>limit ${limit}</p>`);
});

export async function saveAll(items: string[], save: (s: string) => Promise<void>) {
  items.forEach(async (i) => await save(i));
  console.log("all saved");
}

app.listen(3000);
