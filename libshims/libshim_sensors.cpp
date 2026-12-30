/*
 * SPDX-FileCopyrightText: The LineageOS Project
 * SPDX-License-Identifier: Apache-2.0
 */

#include <atomic>

struct ASensorManager;

extern "C" {
ASensorManager* ASensorManager_getInstance();

static std::atomic<ASensorManager*> gCurInstance{nullptr};

ASensorManager* ASensorManager_getInstanceForPackage(const char* /* packageName */) {
    ASensorManager* mgr = ASensorManager_getInstance();
    gCurInstance.store(mgr, std::memory_order_release);
    return mgr;
}

ASensorManager* ASensorManager_getCurInstance() {
    return gCurInstance.load(std::memory_order_acquire);
}
}
