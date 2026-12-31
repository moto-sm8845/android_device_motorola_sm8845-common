#!/usr/bin/env -S PYTHONPATH=../../../tools/extract-utils python3
#
# SPDX-FileCopyrightText: The LineageOS Project
# SPDX-License-Identifier: Apache-2.0
#

import re

from extract_utils.fixups_blob import (
    blob_fixup,
    blob_fixups_user_type,
)
from extract_utils.fixups_lib import (
    lib_fixups,
    lib_fixups_user_type,
)
from extract_utils.main import (
    ExtractUtils,
    ExtractUtilsModule,
)

namespace_imports = [
    'device/motorola/sm8845-common',
    'hardware/qcom-caf/sm8850',
    'hardware/qcom-caf/wlan',
    'hardware/motorola',
    'vendor/qcom/opensource/commonsys-intf/display',
    'vendor/qcom/opensource/commonsys/display',
    'vendor/qcom/opensource/dataservices',
    'vendor/qcom/opensource/display',
]


def lib_fixup_vendor_suffix(lib: str, partition: str, *args, **kwargs):
    return f'{lib}_{partition}' if partition == 'vendor' else None


def blob_fixup_media_profiles_sku3(ctx, file, file_path: str, *args, **kwargs):
    with open(file_path, 'r', encoding='utf-8') as f:
        text = f.read()
    if 'cameraId="4"' in text:
        return
    text = text.replace(
        '<!ATTLIST EncoderProfile cameraId (0|1|2) #REQUIRED>',
        '<!ATTLIST EncoderProfile cameraId (0|1|2|3|4|5) #REQUIRED>',
    )
    m = re.search(
        r'(    <CamcorderProfiles cameraId="2">.*?</CamcorderProfiles>)',
        text,
        re.S,
    )
    if not m:
        raise ValueError(f'cameraId="2" block not found in {file_path}')
    cam2 = m.group(1)
    extra = ''.join(
        '\n\n' + cam2.replace('cameraId="2"', f'cameraId="{cid}"', 1)
        for cid in (3, 4, 5)
    )
    text = text[:m.end()] + extra + text[m.end():]
    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(text)


lib_fixups: lib_fixups_user_type = {
    **lib_fixups,
    (
        'com.qualcomm.qti.dpm.api@1.0',
        'vendor.qti.ImsRtpService-V2-ndk',
        'vendor.qti.diaghal@1.0',
        'vendor.qti.diaghal-V1-ndk',
        'vendor.qti.hardware.dpmaidlservice-V1-ndk',
        'vendor.qti.hardware.dpmservice@1.0',
        'vendor.qti.hardware.dpmservice@1.1',
        'vendor.qti.hardware.qccsyshal@1.0',
        'vendor.qti.hardware.qccsyshal@1.1',
        'vendor.qti.hardware.qccsyshal@1.2',
        'vendor.qti.hardware.qccvndhal@1.0',
        'vendor.qti.hardware.wifidisplaysession@1.0',
        'vendor.qti.ims.callcapabilityaidlservice-V1-ndk',
        'vendor.qti.ims.connectionaidlservice-V1-ndk',
        'vendor.qti.ims.rcssipaidlservice-V1-ndk',
        'vendor.qti.ims.rcsuceaidlservice-V1-ndk',
        'vendor.qti.imsrtpservice@3.0',
        'vendor.qti.imsrtpservice@3.1',
        'vendor.qti.qccsyshal_aidl-V1-ndk',
        'vendor.qti.qccvndhal_aidl-V2-ndk',
    ): lib_fixup_vendor_suffix,
}

blob_fixups: blob_fixups_user_type = {
    # The stock audio core/effect HALs are V3/V4 prebuilts; libqtigefar.so
    # must stay on the same generations instead of being patched to V4/V5.
    # libaudioserviceexampleimpl.so is loaded in-process by the mandatory
    # libaudiocorehal.default.so and needs the two compat shims for symbols
    # Android 17 removed from libaudioutils/libbluetooth_audio_session_aidl.
    'vendor/lib64/libaudioserviceexampleimpl.so': blob_fixup()
        .add_needed('libaudioutils_shim.so')
        .add_needed('libbluetooth_audio_session_aidl_shim.so'),
    'vendor/lib64/libmdmcutback.so': blob_fixup()
        .add_needed('libshim_sensors.so'),
    # Only link media.c2-V1, while the tree's libcodec2_aidl_noisurface builds
    # media.c2-V2; a module cannot carry both generations.
    (
        'vendor/bin/hw/vendor.qti.media.c2@1.0-service',
        'vendor/bin/hw/vendor.qti.media.c2audio@1.0-service',
    ): blob_fixup()
        .replace_needed('android.hardware.media.c2-V1-ndk.so', 'android.hardware.media.c2-V2-ndk.so'),
    'system/framework/WfdCommon.jar': blob_fixup()
        .apktool_patch('blob-patches/WfdCommon.patch'),
    'system_ext/etc/permissions/moto-telephony.xml': blob_fixup()
        .regex_replace('/system/', '/system_ext/'),
    'system_ext/lib64/libwfdservice.so': blob_fixup()
        .replace_needed('android.media.audio.common.types-V4-cpp.so', 'android.media.audio.common.types-V5-cpp.so'),
    'system_ext/priv-app/ims/ims.apk': blob_fixup()
        .apktool_patch('ims-patches'),
    (
        'vendor/bin/init.kernel.post_boot.sh',
        'vendor/bin/init.kernel.post_boot-memory.sh',
    ): blob_fixup()
        .regex_replace('ro.boot.using_zram_from_fstab', 'ro.vendor.zram.swapon'),
    'vendor/etc/init/init.vendor.wlan.rc': blob_fixup()
        .regex_replace(r'\nservice wifi_qos_daemon[\s\S]*', '\n'),
    # fstab.qcom mounts modem as ext4; the charger fstab still says vfat.
    'vendor/etc/charger_fstab.qcom': blob_fixup()
        .regex_replace(
            r'(/dev/block/bootdevice/by-name/modem\s+/vendor/firmware_mnt\s+)vfat\s+ro,shortname=lower,uid=1000,gid=1000,dmask=227,fmask=337,context=u:object_r:firmware_file:s0',
            r'\1ext4    ro,nosuid,nodev,context=u:object_r:firmware_file:s0',
        ),
    # The stock ROM ships no msm_irqbalance binary or config; drop the dead service.
    'vendor/etc/init/hw/init.qti.kernel.rc': blob_fixup()
        .regex_replace(
            r'\nservice vendor\.msm_irqbalance [^\n]*\n(?:[ \t]+[^\n]*\n)*',
            '\n',
        )
        .regex_replace(r'\non property:vendor\.pasr\.enabled=false\n[ \t]+stop pasr-hal\n', '\n'),

    'vendor/etc/sensors/hals.conf': blob_fixup()
        .add_line_if_missing('sensors.moto_ext.so'),
    'vendor/etc/seccomp_policy/qwesd@2.0.policy': blob_fixup()
        .add_line_if_missing('pipe2: 1'),
    # SM8845 devices expose 6 camera IDs (0..5, with logical multi-camera on 4);
    # stock media_profiles_canoe_sku3.xml stops at cameraId="2", causing
    # MotCamera5 VideoMode to fail CamcorderProfile lookup and crash.
    'vendor/etc/media_profiles_canoe_sku3.xml': blob_fixup()
        .call(blob_fixup_media_profiles_sku3),
    'vendor/etc/public.libraries.txt': blob_fixup()
        .regex_replace(
            r'(?:libiqi_bridge|libportrait_repair_qnn|libarcsoft_turbo_hdr_raw|libarcsoft_turbo_hdr_raw_portrait|libarcsoft_turbo_fusion_raw_super_night|libarcsoft_turbo_fusion_raw_portrait_super_night|libarcsoft_tf_sr|libarcsoft_turbo_motion_capture_raw|libarcsoft_stellartrack|libarcsoft_tf_portrait_distortion_correction|libhyperzoom\.arcsoft|libarcsoft_dualcam_refocus_image|libarcsoft_dualcam_refocus_preview|libarcsoft_dualcam_refocus_image_8845|libarcsoft_dualcam_refocus_preview_8845)\.so\n',
            '',
        ),
    'vendor/lib64/libpostprocclient.moto.so': blob_fixup()
        .replace_needed('vendor.qti.hardware.camera.offlinecamera-V2-ndk.so', 'vendor.qti.hardware.camera.offlinecamera-V3-ndk.so')
        .replace_needed('android.hardware.camera.device-V2-ndk.so', 'android.hardware.camera.device-V3-ndk.so')
        .replace_needed('android.hardware.camera.metadata-V2-ndk.so', 'android.hardware.camera.metadata-V3-ndk.so')
        .replace_needed('android.hardware.graphics.common-V6-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    # Android 17 has no cgroup v1 cpuset; use a task profile instead.
    (
        'vendor/etc/init/vendor.qti.media.c2@1.0-service.rc',
        'vendor/etc/init/vendor.qti.media.c2audio@1.0-service.rc',
    ): blob_fixup()
        .regex_replace(r'writepid /dev/cpuset/foreground/tasks', 'task_profiles ProcessCapacityHigh'),
    # Only the 64-bit wfdservice binary is shipped.
    'system_ext/etc/init/wfdservice.rc': blob_fixup()
        .regex_replace(
            r'\nservice wfdservice /system_ext/bin/wfdservice\n(?:[ \t]+[^\n]*\n)*',
            '\n',
        )
        .regex_replace(r'\non property:vendor\.wfdservice=(?:enable|disable)\n[ \t]+(?:start|stop) wfdservice\n', '\n'),
    # No vendor.tzlogd-dump service exists.
    'vendor/etc/init/android.hardware.secure_element-service.qti.rc': blob_fixup()
        .regex_replace(r'\non property:ro\.product\.is_production=false && property:persist\.vendor\.ese\.mute=\*\n[ \t]+start vendor\.tzlogd-dump\n', '\n'),
    'vendor/bin/hw/motorola.hardware.sensorext-service': blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v34.so'),
    # Stock audioeffecthal and libquasar were built against Android 16's
    # libtinyxml2 (sizeof(XMLDocument) == 776); Android 17's libtinyxml2 11.0
    # grew XMLDocument to 880 bytes and overflows their stack frames.
    (
        'vendor/bin/hw/vendor.qti.hardware.display.composer-service',
        'vendor/lib64/hw/libaudioeffecthal.qti.so',
        'vendor/lib64/libsdmclient.so',
        'vendor/lib64/libsdmcore.so',
        'vendor/lib64/soundfx/libquasar.so',
    ): blob_fixup()
        .replace_needed('libtinyxml2.so', 'libtinyxml2-v36.so'),
    # onekeymint-service-qti registers ISecureClock/default and
    # ISharedSecret/default with VINTF stability and aborts main() if
    # servicemanager rejects either one.
    'vendor/etc/vintf/manifest/android.hardware.security.onekeymint-service-qti.xml': blob_fixup()
        .regex_replace(
            r'</manifest>',
            '    <hal format="aidl">\n'
            '        <name>android.hardware.security.secureclock</name>\n'
            '        <version>1</version>\n'
            '        <fqname>ISecureClock/default</fqname>\n'
            '    </hal>\n'
            '    <hal format="aidl">\n'
            '        <name>android.hardware.security.sharedsecret</name>\n'
            '        <version>1</version>\n'
            '        <fqname>ISharedSecret/default</fqname>\n'
            '    </hal>\n'
            '</manifest>',
        ),
    # libgralloctypes (in-tree) builds graphics.common-V7.
    'vendor/lib64/libqcodec2_core.so': blob_fixup()
        .add_needed('libcodec2_shim.so')
        .replace_needed('android.hardware.graphics.common-V5-ndk.so', 'android.hardware.graphics.common-V7-ndk.so'),
    # The stock blob carries the generic runtime's soname, but the QNN build
    # links it by the _qnn name; without this the fix lives only in the vendor
    # checkout and a re-extract reverts it.
    # The stock fragments declare android.hardware.media.c2 without a version,
    # which defaults to 1, but the services link media.c2-V2-ndk; without the
    # bump servicemanager refuses the registration and every HW codec is gone.
    (
        'vendor/etc/vintf/manifest/c2_manifest_vendor.xml',
        'vendor/etc/vintf/manifest/c2_manifest_vendor_audio.xml',
    ): blob_fixup()
        .regex_replace(r'(\s*)(<name>android\.hardware\.media\.c2</name>)(?:\s*<version>\d+</version>)?', r'\1\2\1<version>2</version>'),
    'vendor/lib64/libhta_hexagon_runtime_qnn.so': blob_fixup()
        .fix_soname(),
    'vendor/lib64/sensors.moto.so': blob_fixup()
        .add_needed('libbase_shim.so'),
    'vendor/lib64/vendor.libdpmframework.so': blob_fixup()
        .add_needed('libhidlbase_shim.so'),
}  # fmt: skip

module = ExtractUtilsModule(
    'sm8845-common',
    'motorola',
    blob_fixups=blob_fixups,
    lib_fixups=lib_fixups,
    namespace_imports=namespace_imports,
)

if __name__ == '__main__':
    utils = ExtractUtils.device(module)
    utils.run()
