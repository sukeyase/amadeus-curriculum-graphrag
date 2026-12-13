import http from 'node:http';
import {getLlama} from './tools/qwen-runtime/node_modules/node-llama-cpp/dist/index.js';
const [modelPath,portText]=process.argv.slice(2);
const llama=await getLlama({gpu:false,build:'never',logLevel:'error'});
const model=await llama.loadModel({modelPath,gpuLayers:0});
const context=await model.createEmbeddingContext({contextSize:4096,batchSize:4096,threads:4});
let queue=Promise.resolve();
const server=http.createServer(async(req,res)=>{
 res.setHeader('Content-Type','application/json');
 if(req.url==='/health'){res.end('{"status":"ok"}');return;}
 if(req.url!=='/v1/embeddings'||req.method!=='POST'){res.writeHead(404);res.end('{"error":"not found"}');return;}
 try{
  let body='';for await(const chunk of req){body+=chunk;if(body.length>512000)throw new Error('Request too large');}
  const payload=JSON.parse(body),input=Array.isArray(payload.input)?payload.input:[payload.input];
  if(!input.length||input.length>16||input.some(t=>typeof t!=='string'))throw new Error('Invalid input');
  const work=queue.then(async()=>{
   const data=[];
   for(let index=0;index<input.length;index++){
    const tokens=model.tokenize(input[index],true);
    const embedding=await context.getEmbeddingFor(tokens);
    data.push({index,object:'embedding',embedding:Array.from(embedding.vector)});
   }
   return data;
  });queue=work.catch(()=>{});
  res.end(JSON.stringify({object:'list',model:'qwen3-embedding-0.6b-q8',data:await work}));
 }catch(e){res.writeHead(400);res.end(JSON.stringify({error:e.message}));}
});
server.listen(Number(portText),'127.0.0.1',()=>console.log('Qwen embedding CPU worker ready'));

process.stdin.on('end', () => process.exit(0));
process.stdin.resume();
