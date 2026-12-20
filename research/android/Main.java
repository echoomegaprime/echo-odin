package com.echoop.odinthor.solar;
import android.app.*;
import android.app.job.*;
import android.content.*;
import android.graphics.Color;
import android.os.*;
import android.telephony.SmsManager;
import android.widget.*;
import java.io.*;
import java.net.*;
import java.time.Instant;
import java.util.concurrent.*;
import org.json.*;

public class Main extends Activity {
 static final String SMS="android.permission.SEND_SMS", POST="android.permission.POST_NOTIFICATIONS";
 static final Object gate=new Object();
 static final java.util.concurrent.atomic.AtomicBoolean busy=new java.util.concurrent.atomic.AtomicBoolean();
 static SharedPreferences prefs(Context c){return c.getSharedPreferences("solar",0);}
 static long now(){return System.currentTimeMillis()/1000;}
 static boolean enabled(Context c){return prefs(c).getLong("since",0)>0 && c.checkSelfPermission(SMS)==0;}
 static void start(Context c){
  if(!enabled(c))return;
  c.startForegroundService(new Intent(c,Monitor.class));
  try{
   int result=c.getSystemService(JobScheduler.class).schedule(new JobInfo.Builder(7,new ComponentName(c,Backup.class))
     .setPersisted(true).setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY).setPeriodic(900000).build());
   android.util.Log.i("OdinFeed","Backup scheduled "+result);
  }catch(RuntimeException e){android.util.Log.e("OdinFeed","Backup unavailable "+e.getClass().getSimpleName());}
 }
 static void stop(Context c){
  synchronized(gate){prefs(c).edit().remove("since").commit();}
  c.getSystemService(JobScheduler.class).cancel(7);
  c.stopService(new Intent(c,Monitor.class));
 }
 LinearLayout col; TextView info; Button toggle;
 TextView line(String s,int size,int color){
  TextView v=new TextView(this);v.setText(s);v.setTextSize(size);v.setTextColor(color);
  v.setPadding(0,22,0,15);col.addView(v);return v;
 }
 Button button(String title){
  Button b=new Button(this);b.setText(title);b.setAllCaps(false);b.setTextColor(Color.rgb(4,24,40));
  b.setBackgroundTintList(android.content.res.ColorStateList.valueOf(Color.rgb(111,228,206)));
  col.addView(b);return b;
 }
 void refresh(){
  SharedPreferences p=prefs(this);
  toggle.setText(enabled(this)?"Stop automatic texts":"Enable automatic texts");
  info.setText((enabled(this)?"ENABLED":"OFF · Preview only")+"\n"+p.getString("status","Checking solar feed…")+"\n"+p.getString("last","No SMS reports yet"));
 }
 final Runnable redraw=new Runnable(){public void run(){refresh();info.postDelayed(this,2000);}};
 public void onResume(){super.onResume();redraw.run();}
 public void onPause(){info.removeCallbacks(redraw);super.onPause();}
 void enable(){
  if(checkSelfPermission(SMS)!=0){Toast.makeText(this,"SMS permission required",Toast.LENGTH_LONG).show();return;}
  prefs(this).edit().putLong("since",now()+1).commit();start(this);refresh();
 }
 public void onRequestPermissionsResult(int code,String[] names,int[] results){
  super.onRequestPermissionsResult(code,names,results);if(code==42)enable();
 }
 public void onCreate(Bundle state){
  super.onCreate(state);
  ScrollView sc=new ScrollView(this);col=new LinearLayout(this);col.setOrientation(1);
  int pad=(int)(24*getResources().getDisplayMetrics().density);
  col.setPadding(pad,pad*3,pad,pad*2);sc.setBackgroundColor(0xff071827);sc.addView(col);setContentView(sc);
  line("ODIN   /   THOR      •      SOLAR",16,0xff81e4d4);
  line("Space weather",31,Color.WHITE);
  info=line("",17,0xffb3d8ff);
  line("All reported GOES flare classes, Earth arrival estimates and NOAA geomagnetic alerts. Research notices only.",16,0xffdbe5ec);
  line("Texts go from this SIM to Bobby and Jason only. Frequent messages and carrier charges are possible. Android may delay background checks.",15,0xfff4cc8d);
  toggle=button("");
  toggle.setOnClickListener(v->{
   if(enabled(this)){stop(this);refresh();}
   else if(checkSelfPermission(SMS)!=0)requestPermissions(new String[]{SMS,POST},42);
   else enable();
  });
  button("Check feed without sending").setOnClickListener(v->new Thread(()->poll(getApplicationContext(),false)).start());
  button("Open ODINTHOR Watch").setOnClickListener(v->startActivity(new Intent(Intent.ACTION_VIEW,android.net.Uri.parse("https://odinthor.echo-op.com/globe/watch/#network"))));
  if(enabled(this))start(this);else new Thread(()->poll(getApplicationContext(),false)).start();
 }
 public static class Monitor extends Service {
  ScheduledExecutorService timer=Executors.newSingleThreadScheduledExecutor();
  public IBinder onBind(Intent i){return null;}
  public void onCreate(){
   getSystemService(NotificationManager.class).createNotificationChannel(new NotificationChannel("monitor","Solar monitor",2));
   PendingIntent open=PendingIntent.getActivity(this,0,new Intent(this,Main.class),PendingIntent.FLAG_IMMUTABLE);
   startForeground(8,new Notification.Builder(this,"monitor").setSmallIcon(android.R.drawable.ic_dialog_info)
     .setContentTitle("ODINTHOR solar texts enabled").setContentText("Tap to review or stop").setContentIntent(open).setOngoing(true).build());
   timer.scheduleWithFixedDelay(()->{if(enabled(this))poll(this,true);else stopSelf();},0,120,TimeUnit.SECONDS);
  }
  public int onStartCommand(Intent i,int flags,int id){return START_STICKY;}
  public void onDestroy(){timer.shutdownNow();super.onDestroy();}
 }
 public static class Backup extends JobService {
  public boolean onStartJob(JobParameters p){new Thread(()->{try{if(enabled(this))poll(this,true);}finally{jobFinished(p,false);}}).start();return true;}
  public boolean onStopJob(JobParameters p){return false;}
 }
 static long stamp(String s){return Instant.parse(s).getEpochSecond();}
 static boolean valid(JSONObject d,String k)throws Exception{
  String s=d.getJSONObject("sources").getJSONObject(k).getString("status");return s.equals("ok")||s.equals("cached");
 }
 static void poll(Context c,boolean live){
  if(!busy.compareAndSet(false,true))return;
  try{
   HttpURLConnection h=(HttpURLConnection)new URL("https://odinthor.echo-op.com/globe/data/solar-events.json").openConnection();
   h.setUseCaches(false);h.setInstanceFollowRedirects(false);h.setConnectTimeout(10000);h.setReadTimeout(10000);
   if(h.getResponseCode()!=200)throw new IOException();
   ByteArrayOutputStream b=new ByteArrayOutputStream();
   try(InputStream in=h.getInputStream()){byte[] buf=new byte[8192];int n;
    while((n=in.read(buf))!=-1){b.write(buf,0,n);if(b.size()>2000000)throw new IOException();}
   }finally{h.disconnect();}
   JSONObject d=new JSONObject(b.toString("UTF-8"));String updated=d.getString("updated_utc");
   long age=now()-stamp(updated);if(age<0||age>600)throw new IOException("stale");
   for(String group:new String[]{"flares","alerts","arrivals"}){
    JSONArray a=d.getJSONArray(group);
    for(int i=0;i<a.length();i++)try{
     JSONObject x=a.getJSONObject(i);String msg,key;long t,until;
     if(group.equals("flares")){
      if(!valid(d,x.optBoolean("latest_only")?"latest":"flares"))continue;
      String cls=x.getString("flare_class");if(!cls.matches("[ABCMX][0-9]{1,3}([.][0-9]{1,3})?"))continue;
      t=stamp(x.getString("begin_utc"));key="f"+t;until=t+3600;
      msg="GOES flare "+cls+" onset "+Instant.ofEpochSecond(t)+". No CME implied.";
     }else if(group.equals("alerts")){
      if(!valid(d,"alerts"))continue;
      t=stamp(x.getString("time_utc"));until=t+1800;
      String title=x.getString("title").toLowerCase(java.util.Locale.ROOT);
      String type=title.contains("geomagnetic")?"geomagnetic":title.contains("k-index")?"K-index":title.contains("sudden impulse")?"sudden impulse":null;
      if(type==null)continue;key="a"+t+type;msg="NOAA "+type+" alert "+Instant.ofEpochSecond(t);
     }else{
      if(!valid(d,"donki"))continue;
      t=stamp(x.getString("issued_utc"));long eta=stamp(x.getString("time_utc"));until=Math.min(t+7200,eta);
      key="e"+eta;msg="NASA estimated Earth shock arrival "+Instant.ofEpochSecond(eta)+". Timing uncertain.";
     }
     if(live && t<=now() && now()<until)send(c,key,t,until,"ODINTHOR "+msg);
    }catch(JSONException|java.time.DateTimeException ignored){}
   }
   status(c,"Feed "+updated+" · "+d.getJSONArray("flares").length()+" flare records");
  }catch(Exception ex){status(c,"Check failed or feed stale · "+ex.getClass().getSimpleName());}
  finally{busy.set(false);}
 }
 static void status(Context c,String s){prefs(c).edit().putString("status",s).apply();android.util.Log.i("OdinFeed",s);}
 static PendingIntent callback(Context c,String key,boolean delivery){
  Intent i=new Intent(c,Receipt.class).setData(android.net.Uri.fromParts("odin",key,null)).setAction(delivery?"delivery":"sent");
  return PendingIntent.getBroadcast(c,0,i,PendingIntent.FLAG_IMMUTABLE);
 }
 static void send(Context c,String key,long t,long until,String msg){
  SharedPreferences p=prefs(c);
  for(int slot=0;slot<2;slot++)synchronized(gate){
   if(!enabled(c)||t<p.getLong("since",Long.MAX_VALUE)||now()>=until)return;
   String id=slot+"-"+key;String state=p.getString(id,"");
   if(!state.isEmpty()&&!state.equals("retry"))continue;
   if(p.getLong(id+"next",0)>now())continue;
   int count=p.getInt(id+"tries",0);if(count>=4)continue;
   if(!p.edit().putString(id,"pending").putInt(id+"tries",count+1).putLong(id+"next",now()+(120L<<count)).commit())continue;
   try{c.getSystemService(SmsManager.class).sendTextMessage(Destinations.NUMBERS[slot],null,msg,callback(c,id,false),callback(c,id,true));}
   catch(Exception e){p.edit().putString(id,"unknown").putString("last","Unconfirmed SMS · check your SIM").apply();}
  }
 }
 public static class Receipt extends BroadcastReceiver {
  public void onReceive(Context c,Intent i){
   synchronized(gate){
    String id=i.getData().getSchemeSpecificPart();SharedPreferences p=prefs(c);
    if(!p.contains(id)||p.getString(id,"").equals("delivered"))return;
    int r=getResultCode();boolean report="delivery".equals(i.getAction());
    String state=report?"carrier report received":r==RESULT_OK?"sent":(r==SmsManager.RESULT_ERROR_RADIO_OFF||r==SmsManager.RESULT_ERROR_NO_SERVICE)&&p.getInt(id+"tries",0)<4?"retry":"failed";
    p.edit().putString(id,state).putString("last",(id.startsWith("0")?"Bobby":"Jason")+" · "+state+" · "+Instant.ofEpochSecond(now())).commit();
   }
  }
 }
}
