// Imágenes temporales para la vista opcional dentro de ByotSales. No se guardan.
export class LivePreview {
  constructor(page,canShow,onFrame,{interval=1500}={}){
    Object.assign(this,{page,canShow,onFrame,interval,enabled:false,running:false,timer:null});
  }
  setEnabled(enabled){
    this.enabled=enabled;clearInterval(this.timer);this.timer=null;
    if(enabled){this.timer=setInterval(()=>this.capture(),this.interval);this.timer.unref();void this.capture()}
  }
  async capture(){
    if(!this.enabled||this.running)return;
    this.running=true;
    try{
      if(!await this.canShow())return;
      const png=await this.page.screenshot({type:'png',scale:'css',timeout:3000});
      if(this.enabled&&await this.canShow())this.onFrame(png.toString('base64'));
    }catch{}finally{this.running=false}
  }
  close(){this.setEnabled(false)}
}
