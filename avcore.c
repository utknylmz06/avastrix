// avcore.c — gerçek zamanlı on-access scanner (fanotify)
// Derle: gcc -O2 -Wall avcore.c -o avcore
// Çalıştır: sudo ./avcore /home /var/www
#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <fcntl.h>
#include <limits.h>
#include <sys/fanotify.h>
#include <sys/stat.h>
#include <sys/wait.h>
#include <pthread.h>

#define MAX_PATH 4096
#define BUF_SIZE (64 * 1024)

// Dış tarayıcı: 0 = temiz, 1 = tehdit, 2 = hata
static int scan_with_engines(const char *path) {
    char cmd[MAX_PATH * 2];
    int rc;

    // Katman 1: YARA (hızlı pattern)
    snprintf(cmd, sizeof(cmd),
        "yara -r -w /var/lib/avcore/rules/index.yar '%s' >/dev/null 2>&1", path);
    rc = system(cmd);
    if (WIFEXITED(rc) && WEXITSTATUS(rc) == 0) {
        // YARA eşleşme buldu (yara return 0 = match)
        return 1;
    }

    // Katman 2: ClamAV (imza + heuristic)
    snprintf(cmd, sizeof(cmd),
        "clamdscan --fdpass --no-summary --quiet '%s' >/dev/null 2>&1", path);
    rc = system(cmd);
    if (WIFEXITED(rc)) {
        int ec = WEXITSTATUS(rc);
        if (ec == 1) return 1;   // FOUND
        if (ec == 0) return 0;   // OK
    }
    return 2; // tarayıcı hatası → güvenli tarafta bırak
}

static void quarantine(const char *path) {
    char dst[MAX_PATH];
    snprintf(dst, sizeof(dst), "/var/lib/avcore/quarantine/%lu_%s",
             (unsigned long)time(NULL), strrchr(path, '/') + 1);
    if (rename(path, dst) == 0)
        fprintf(stderr, "[Q] karantina: %s -> %s\n", path, dst);
    else
        fprintf(stderr, "[Q] taşınamadı %s: %s\n", path, strerror(errno));
}

static void *worker(void *arg) {
    struct fanotify_event_metadata *m = arg;
    char path[MAX_PATH];
    char procfd[64];
    snprintf(procfd, sizeof(procfd), "/proc/self/fd/%d", m->fd);
    ssize_t n = readlink(procfd, path, sizeof(path) - 1);
    if (n < 0) { close(m->fd); free(m); return NULL; }
    path[n] = 0;

    int verdict = scan_with_engines(path);
    if (verdict == 1) {
        fprintf(stderr, "[!] TEHDİT: %s\n", path);
        quarantine(path);
    }
    close(m->fd);
    free(m);
    return NULL;
}

int main(int argc, char **argv) {
    if (argc < 2) { fprintf(stderr, "kullanım: %s <dizin>...\n", argv[0]); return 1; }

    int fd = fanotify_init(FAN_CLASS_CONTENT | FAN_CLOEXEC | FAN_NONBLOCK,
                           O_RDONLY | O_LARGEFILE | O_CLOEXEC);
    if (fd < 0) { perror("fanotify_init"); return 1; }

    for (int i = 1; i < argc; i++) {
        // FAN_OPEN_PERM = açılmadan ÖNCE izin iste (bloklayabilirsin)
        if (fanotify_mark(fd, FAN_MARK_ADD | FAN_MARK_MOUNT,
                          FAN_OPEN_PERM | FAN_ACCESS_PERM,
                          AT_FDCWD, argv[i]) < 0) {
            perror("fanotify_mark"); return 1;
        }
        fprintf(stderr, "[*] izleniyor: %s\n", argv[i]);
    }

    char buf[BUF_SIZE];
    for (;;) {
        ssize_t len = read(fd, buf, sizeof(buf));
        if (len <= 0) { if (errno == EAGAIN) { usleep(10000); continue; } break; }

        struct fanotify_event_metadata *m = (void *)buf;
        while (FAN_EVENT_OK(m, len)) {
            if (m->mask & FAN_OPEN_PERM) {
                struct fanotify_event_metadata *copy = malloc(sizeof(*m));
                memcpy(copy, m, sizeof(*m));
                copy->fd = dup(m->fd);   // thread'e devret
                pthread_t t;
                pthread_create(&t, NULL, worker, copy);
                pthread_detach(t);
                // izni hemen ver — tarama arka planda, tehditse karantinaya girer
                struct fanotify_response r = { .fd = m->fd, .response = FAN_ALLOW };
                write(fd, &r, sizeof(r));
            }
            m = FAN_EVENT_NEXT(m, len);
        }
    }
    return 0;
}
