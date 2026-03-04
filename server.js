const { spawn } = require("child_process");
const express = require("express");
const multer = require("multer");
const cors = require("cors");
const path = require("path");

const app = express();
app.use(cors());
app.use(express.json());
app.use(express.static(__dirname));

// Storage setup for uploaded files
const storage = multer.diskStorage({
  destination: function (req, file, cb) {
    cb(null, "uploads/");
  },
  filename: function (req, file, cb) {
    cb(null, Date.now() + path.extname(file.originalname));
  },
});

const upload = multer({ storage: storage });

// Test route
app.get("/", (req, res) => {
  res.send("Resume Analyzer Backend Running");
});

// Upload route
app.post("/upload", upload.single("resume"), (req, res) => {
  res.json({
    message: "File uploaded successfully",
    file: req.file,
  });
});

// ✅ Analyze route (keep it BEFORE listen)
app.post("/analyze", upload.single("resume"), (req, res) => {
  if (!req.file) {
    return res.status(400).json({ error: "Please upload a file with key name: resume" });
  }

  const filePath = req.file.path;

  const python = spawn("python", ["../python-ai/analyze.py", filePath]);

  let data = "";
  let errData = "";

  python.stdout.on("data", (chunk) => {
    data += chunk.toString();
  });

  python.stderr.on("data", (err) => {
    errData += err.toString();
  });

  python.on("close", (code) => {
    if (code !== 0) {
      return res.status(500).json({ error: "Python script failed", details: errData });
    }
    try {
      const result = JSON.parse(data);
      res.json(result);
    } catch (e) {
      res.status(500).json({ error: "Failed to parse Python output", raw: data });
    }
  });
});

const PORT = 5000;
app.listen(PORT, () => {
  console.log(`Server running on port ${PORT}`);
});