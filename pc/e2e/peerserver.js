const http = require('http'), express = require('express'), { ExpressPeerServer } = require('peer');
const app = express(); const server = http.createServer(app);
app.use('/', ExpressPeerServer(server, { path: '/' }));
server.listen(9000, '127.0.0.1', () => console.log('peer server on 9000'));
