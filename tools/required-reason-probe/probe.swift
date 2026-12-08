import Foundation
import UIKit

// One use of every API Apple lists under NSPrivacyAccessedAPIType, Swift spelling.
// Compiled by run.sh; the output is the evidence behind the symbol and selector names in
// src/preflight/data/required_reason_apis.yaml.
@inline(never) func fileTimestamp(url: URL, path: String) throws {
    let attrs = try FileManager.default.attributesOfItem(atPath: path)
    _ = attrs[.creationDate]
    _ = attrs[.modificationDate]
    let values = try url.resourceValues(forKeys: [.creationDateKey, .contentModificationDateKey])
    _ = values.creationDate
    _ = UIDocument(fileURL: url).fileModificationDate
    var st = stat()
    _ = stat(path, &st)
    _ = fstat(0, &st)
    _ = lstat(path, &st)
    _ = fstatat(0, path, &st, 0)
    var list = attrlist()
    var buf = [UInt8](repeating: 0, count: 64)
    _ = getattrlist(path, &list, &buf, buf.count, 0)
    _ = fgetattrlist(0, &list, &buf, buf.count, 0)
    _ = getattrlistat(0, path, &list, &buf, buf.count, 0)
    _ = getattrlistbulk(0, &list, &buf, buf.count, 0)
}

@inline(never) func bootTime() -> Double {
    _ = mach_absolute_time()
    return ProcessInfo.processInfo.systemUptime
}

@inline(never) func diskSpace(url: URL, path: String) throws {
    let values = try url.resourceValues(forKeys: [
        .volumeAvailableCapacityKey, .volumeAvailableCapacityForImportantUsageKey,
        .volumeAvailableCapacityForOpportunisticUsageKey, .volumeTotalCapacityKey,
    ])
    _ = values.volumeAvailableCapacity
    let attrs = try FileManager.default.attributesOfFileSystem(forPath: path)
    _ = attrs[.systemFreeSize]
    _ = attrs[.systemSize]
    var fs = statfs()
    _ = statfs(path, &fs)
    _ = fstatfs(0, &fs)
    var vfs = statvfs()
    _ = statvfs(path, &vfs)
    _ = fstatvfs(0, &vfs)
}

@inline(never) func keyboards() -> Int { UITextInputMode.activeInputModes.count }

@inline(never) func defaults() -> String? { UserDefaults.standard.string(forKey: "k") }
