const vscode=require('vscode');
const http=require('http');
function ask(body){
 return new Promise((resolve,reject)=>{
  const data=JSON.stringify({model:'studytutor',messages:[{role:'user',content:'Режим: программирование. Действие: '+body.task+'\n'+body.question}],stream:false});
  const req=http.request({hostname:'127.0.0.1',port:8765,path:'/v1/chat/completions',method:'POST',headers:{'Content-Type':'application/json','Content-Length':Buffer.byteLength(data)}},res=>{
   let text='';res.setEncoding('utf8');res.on('data',s=>{text+=s;if(text.length>100000)req.destroy(new Error('Слишком длинный ответ'))});
   res.on('end',()=>{try{const r=JSON.parse(text);if(res.statusCode!==200)throw Error(r.error?.message||r.error||'Ошибка сервиса');resolve(r)}catch(e){reject(e)}});
  });
  req.setTimeout(1800000,()=>req.destroy(new Error('Истекло время ожидания')));
  req.on('error',reject);req.end(data);
 });
}
function activate(context){
 const out=vscode.window.createOutputChannel('ИИ-репетитор');context.subscriptions.push(out);
 for(const [command,task] of [['explain','Объясни'],['check','Проверь решение'],['hint','Подскажи']]){
  context.subscriptions.push(vscode.commands.registerCommand('studytutor.'+command,async()=>{
   const editor=vscode.window.activeTextEditor;
   const code=editor?.document.getText(editor.selection);
   if(!code){vscode.window.showInformationMessage('Выдели фрагмент кода.');return}
   if(code.length>2600){vscode.window.showWarningMessage('Выдели не более 2600 символов.');return}
   const question=await vscode.window.showInputBox({prompt:'Дополнительный вопрос (необязательно)',value:'',validateInput:s=>s.length>250?'Максимум 250 символов':null});
   if(question===undefined)return;
   await vscode.window.withProgress({location:vscode.ProgressLocation.Notification,title:'ИИ-репетитор проверяет код локально',cancellable:false},async()=>{
    try{
     const r=await ask({mode:'code',task,question:question+'\nКод ('+editor.document.languageId+'):\n'+code});
     out.clear();out.appendLine(r.choices?.[0]?.message?.content||'Пустой ответ');out.show(true);
    }catch(e){vscode.window.showErrorMessage('ИИ-репетитор: '+e.message)}
   });
  }));
 }
}
module.exports={activate};
