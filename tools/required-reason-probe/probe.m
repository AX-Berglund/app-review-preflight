#import <Foundation/Foundation.h>
#import <UIKit/UIKit.h>
#include <sys/stat.h>
#include <sys/attr.h>
#include <sys/mount.h>
#include <sys/statvfs.h>
#include <mach/mach_time.h>
#include <unistd.h>

// The same APIs, Objective-C / C spelling. See probe.swift and run.sh.
void probe(NSURL *url, const char *path) {
    NSDictionary *attrs = [[NSFileManager defaultManager] attributesOfItemAtPath:@(path) error:NULL];
    (void)attrs[NSFileCreationDate];
    (void)attrs[NSFileModificationDate];
    NSDictionary *vals = [url resourceValuesForKeys:@[NSURLCreationDateKey, NSURLContentModificationDateKey,
        NSURLVolumeAvailableCapacityKey, NSURLVolumeAvailableCapacityForImportantUsageKey,
        NSURLVolumeAvailableCapacityForOpportunisticUsageKey, NSURLVolumeTotalCapacityKey] error:NULL];
    (void)vals;
    (void)[[[UIDocument alloc] initWithFileURL:url] fileModificationDate];
    struct stat st; stat(path, &st); fstat(0, &st); lstat(path, &st); fstatat(0, path, &st, 0);
    struct attrlist al = {0}; char buf[64];
    getattrlist(path, &al, buf, sizeof buf, 0); fgetattrlist(0, &al, buf, sizeof buf, 0);
    getattrlistat(0, path, &al, buf, sizeof buf, 0); getattrlistbulk(0, &al, buf, sizeof buf, 0);
    (void)mach_absolute_time();
    (void)[NSProcessInfo processInfo].systemUptime;
    NSDictionary *fs = [[NSFileManager defaultManager] attributesOfFileSystemForPath:@(path) error:NULL];
    (void)fs[NSFileSystemFreeSize]; (void)fs[NSFileSystemSize];
    struct statfs sfs; statfs(path, &sfs); fstatfs(0, &sfs);
    struct statvfs svfs; statvfs(path, &svfs); fstatvfs(0, &svfs);
    (void)[UITextInputMode activeInputModes];
    (void)[[NSUserDefaults standardUserDefaults] stringForKey:@"k"];
}
