const express = require('express');
function health(req, res) { return res.send('ok'); }
const app = express();
app.get('/health', health);
