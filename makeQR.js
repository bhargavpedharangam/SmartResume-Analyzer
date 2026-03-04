const QRCode = require("qrcode");

const url = "http://192.168.1.5:5000/index.html"; // change IP

QRCode.toFile("resume_qr.png", url, { width: 300 }, (err) => {
  if (err) console.error(err);
  else console.log("QR saved as resume_qr.png");
});