/* Fixed-operation launchd controller. No shell/user paths or privileged model execution. */
#include <launch.h>
#include <sys/socket.h>
#include <sys/un.h>
#include <sys/wait.h>
#include <sys/stat.h>
#include <sys/time.h>
#include <sys/types.h>
#include <pwd.h>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#include <errno.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <libproc.h>

#define BASE "/Library/Application Support/StudyTutor"
#define SOCKET_PATH "/var/run/tech.studytutor.control.sock"
#define AUTO_PATH BASE "/autostart"
static const char *labels[]={"tech.studytutor.local","tech.studytutor.webui"};
static const char *accounts[]={"_studytutor","_studywebui"};

static int launch(const char *verb, int i, int file) {
    char arg[512];
    snprintf(arg,sizeof arg,file ? BASE "/services/%s.plist" : "system/%s",labels[i]);
    pid_t p=fork();
    if(p<0)return -1;
    if(!p){
        int fd=open("/dev/null",O_RDWR);
        if(fd>=0){dup2(fd,STDIN_FILENO);dup2(fd,STDOUT_FILENO);dup2(fd,STDERR_FILENO);if(fd>2)close(fd);}
        if(file) execl("/bin/launchctl","launchctl",verb,"system",arg,(char *)0);
        else execl("/bin/launchctl","launchctl",verb,arg,(char *)0);
        _exit(127);
    }
    int status;
    while(waitpid(p,&status,0)<0){if(errno!=EINTR)return -1;}
    return WIFEXITED(status)?WEXITSTATUS(status):-1;
}
static int loaded(int i){return launch("print",i,0)==0;}
static int auto_enabled(void){return access(AUTO_PATH,F_OK)==0;}
static int service_uid(uid_t uid){
    for(int i=0;i<2;i++){
        struct passwd *p=getpwnam(accounts[i]);
        if(p && p->pw_uid==uid && uid>=400 && uid<500 &&
           !strcmp(p->pw_shell,"/usr/bin/false"))return 1;
    }
    return 0;
}
static int process_info(long *rss){
    uid_t uids[2]; int valid[2]={0,0};
    for(int i=0;i<2;i++){struct passwd *p=getpwnam(accounts[i]); if(p){uids[i]=p->pw_uid;valid[i]=1;}}
    /* Constant command, numeric UID match; never accept arbitrary PIDs from clients. */
    FILE *p=popen("/bin/ps -axo uid=,rss=,state=","r");
    if(!p)return -1;
    char line[256],state[32];unsigned int uid;long kb;int count=0;*rss=0;
    while(fgets(line,sizeof line,p)){
        if(sscanf(line,"%u %ld %31s",&uid,&kb,state)==3 && state[0]!='Z' &&
           ((valid[0]&&uid==uids[0])||(valid[1]&&uid==uids[1]))){count++;*rss+=kb;}
    }
    return pclose(p)==0?count:-1;
}
static int start_workers(void){
    for(int i=0;i<2;i++){
        if(!loaded(i)&&launch("bootstrap",i,1)!=0)return 0;
    }
    return loaded(0)&&loaded(1);
}
/* Only dedicated non-login service UIDs, never an arbitrary client PID or
 * a process belonging to the logged-in user. Recheck credentials at signal time. */
static void signal_remaining(int sig){
    FILE *p=popen("/bin/ps -axo pid=,uid=,state=","r");
    if(!p)return;
    char line[256],state[32];int pid;unsigned int uid;
    while(fgets(line,sizeof line,p)){
        if(sscanf(line,"%d %u %31s",&pid,&uid,state)!=3 || pid<=1 || state[0]=='Z' || !service_uid(uid))continue;
        struct proc_bsdinfo info;
        if(proc_pidinfo(pid,PROC_PIDTBSDINFO,0,&info,sizeof info)==sizeof info &&
           info.pbi_uid==uid && info.pbi_ruid==uid)kill(pid,sig);
    }
    pclose(p);
}
static int stop_workers(void){
    for(int i=1;i>=0;i--)if(loaded(i))launch("bootout",i,0);
    for(int i=0;i<70;i++){
        long rss=0;int a=loaded(0),b=loaded(1),count=process_info(&rss);
        if(!a&&!b&&count==0)return 1;
        if(i==10||i==30){for(int j=1;j>=0;j--)if(loaded(j))launch("bootout",j,0);}
        if(!a&&!b&&i>=12&&i<40&&i%5==2)signal_remaining(SIGTERM);
        if(!a&&!b&&i>=40&&i%5==0)signal_remaining(SIGKILL);
        usleep(500000);
    }
    return 0;
}
static void reply(int fd,const char *s){
    size_t n=strlen(s);
    while(n){ssize_t w=write(fd,s,n);if(w<=0)return;s+=w;n-=(size_t)w;}
}
static void set_timeout(int fd,int seconds){
    struct timeval t={seconds,0};
    setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&t,sizeof t);
    setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&t,sizeof t);
}
static void serve(int fd){
    set_timeout(fd,2);
    char cmd[32]={0};size_t n=0;int terminated=0;
    while(n<sizeof cmd-1){
        char ch;ssize_t r=read(fd,&ch,1);
        if(r!=1)break;
        if(ch=='\n'){terminated=1;break;}
        if(ch<'a'||ch>'z'){reply(fd,"ERROR invalid command\n");return;}
        cmd[n++]=ch;
    }
    if(!terminated){reply(fd,"ERROR invalid command\n");return;}
    if(strcmp(cmd,"start")==0){reply(fd,start_workers()?"OK\n":"ERROR start failed\n");}
    else if(strcmp(cmd,"stop")==0){
        if(stop_workers())reply(fd,"OK\n");
        else {
            long rss=0;int count=process_info(&rss);char msg[160];
            snprintf(msg,sizeof msg,"ERROR workers remain: gateway=%d webui=%d live=%d rss=%ld MiB\n",loaded(0),loaded(1),count,rss/1024);
            reply(fd,msg);
        }
    }
    else if(strcmp(cmd,"status")==0){
        int a=loaded(0),b=loaded(1);long rss=0;int count=process_info(&rss);
        const char *state=a&&b?"running":(!a&&!b&&count==0?"stopped":"partial");
        char result[96];snprintf(result,sizeof result,"%s %ld %d\n",state,rss/1024,auto_enabled());
        reply(fd,result);
    }else reply(fd,"ERROR invalid command\n");
}
static int client(const char *cmd){
    if(strcmp(cmd,"start")&&strcmp(cmd,"stop")&&strcmp(cmd,"status"))return 2;
    int fd=socket(AF_UNIX,SOCK_STREAM,0);if(fd<0)return 1;
    struct sockaddr_un a;memset(&a,0,sizeof a);a.sun_family=AF_UNIX;
    if(strlen(SOCKET_PATH)>=sizeof a.sun_path){close(fd);return 1;}
    strcpy(a.sun_path,SOCKET_PATH);
    set_timeout(fd,90);
    if(connect(fd,(struct sockaddr *)&a,sizeof a)!=0){perror("StudyTutor control");close(fd);return 1;}
    char request[32];snprintf(request,sizeof request,"%s\n",cmd);reply(fd,request);shutdown(fd,SHUT_WR);
    char result[256];size_t n=0;
    while(n<sizeof result-1){ssize_t r=read(fd,result+n,sizeof result-1-n);if(r<0){close(fd);return 1;}if(r==0)break;n+=(size_t)r;}
    result[n]=0;close(fd);fputs(result,stdout);
    return n==0||strncmp(result,"ERROR",5)==0?1:0;
}
int main(int argc,char **argv){
    signal(SIGPIPE,SIG_IGN);
    if(argc!=2)return 2;
    if(!strcmp(argv[1],"--auto-on")||!strcmp(argv[1],"--auto-off")){
        if(geteuid()!=0)return 1;
        if(!strcmp(argv[1],"--auto-off"))return unlink(AUTO_PATH)==0||errno==ENOENT?0:1;
        int fd=open(AUTO_PATH,O_WRONLY|O_CREAT|O_NOFOLLOW,0644);
        if(fd<0)return 1;close(fd);return 0;
    }
    if(strcmp(argv[1],"--daemon"))return client(argv[1]);
    if(geteuid()!=0)return 1;
    int *fds=NULL;size_t count=0;
    if(launch_activate_socket("Control",&fds,&count)!=0||count!=1)return 1;
    int listener=fds[0];free(fds);
    if(auto_enabled())start_workers();
    for(;;){
        int fd=accept(listener,NULL,NULL);
        if(fd<0){if(errno==EINTR)continue;return 1;}
        serve(fd);close(fd);
    }
}
