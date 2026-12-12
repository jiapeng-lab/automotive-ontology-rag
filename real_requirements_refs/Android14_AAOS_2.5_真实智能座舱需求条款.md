# Google Android 14 CDD — Section 2.5 真实智能座舱/车载需求规范

> 来源：Google 官方 Android 14 Compatibility Definition Document (`https://source.android.com/docs/compatibility/14/android-14-cdd#2_5_automotive_requirements`)，为量产 Android Automotive OS（AAOS）座舱车机必须满足的真实行业需求条款。


### 2.5.1. Hardware

- [7.1.1.1/A-0-1] MUST have a screen at least 6 inches in physical diagonal size.
- [7.1.1.1/A-0-2] MUST have a screen size layout of at least 750 dp x 480 dp.
- [7.2.3/A-0-1] MUST provide the Home function and MAY provide Back and Recent functions.
- [7.2.3/A-0-2] MUST send both the normal and long press event of the Back function (KEYCODE_BACK) to the foreground application.
- [7.3/A-0-1] MUST implement and report GEAR_SELECTION, NIGHT_MODE, PERF_VEHICLE_SPEED and PARKING_BRAKE_ON .
- [7.3/A-0-2] The value of the NIGHT_MODE flag MUST be consistent with dashboard day/night mode and SHOULD be based on ambient light sensor input. The underlying ambient light sensor MAY be the same as Photometer .
- [7.3/A-0-3] MUST provide sensor additional info field TYPE_SENSOR_PLACEMENT as part of SensorAdditionalInfo for every sensor provided.
- [7.3/A-SR1] MAY dead reckon Location by fusing GPS/GNSS with additional sensors. If Location is dead reckoned, it is STRONGLY RECOMMENDED to implement and report the corresponding Sensor types and/or Vehicle Property IDs used.
- [7.3/A-0-4] The Location requested via LocationManager#requestLocationUpdates() MUST NOT be map matched.
- [7.3.1/A-0-4] MUST comply with the Android car sensor coordinate system .
- [7.1.4.1/A-0-1] MUST declare OpenGL ES 3.1 or higher.
- [7.1.4.1/A-0-2] MUST support Vulkan 1.1.
- [7.1.4.1/A-0-3] MUST include Vulkan loader and export all symbols.
- [7.3.1/A-1-1] MUST be able to report events up to a frequency of at least 100 Hz.
- [7.3.1/A-SR-1] Are STRONGLY RECOMMENDED to implement the composite sensor for limited axes accelerometer.
- [7.3.1/A-1-3] MUST implement and report TYPE_ACCELEROMETER_LIMITED_AXES sensor.
- [7.3.1/A-1-4] MUST implement and report TYPE_ACCELEROMETER_LIMITED_AXES_UNCALIBRATED sensor.
- [7.3.4/A-2-1] MUST be able to report events up to a frequency of at least 100 Hz.
- [7.3.4/A-2-3] MUST be capable of measuring orientation changes up to 250 degrees per second.
- [7.3.4/A-SR-1] Are STRONGLY RECOMMENDED to configure the gyroscope’s measurement range to +/-250dps in order to maximize the resolution possible.
- [7.3.4/A-SR-2] Are STRONGLY RECOMMENDED to implement the composite sensor for limited axes gyroscope.
- [7.3.4/A-4-1] MUST implement and report TYPE_GYROSCOPE_LIMITED_AXES sensor.
- [7.3.4/A-4-2] MUST implement and report TYPE_GYROSCOPE_LIMITED_AXES_UNCALIBRATED sensor.
- [7.3.3/A-3-1] MUST determine location the very first time the GPS/GNSS receiver is turned on or after 4+ days within 60 seconds.
- [7.3.3/A-3-2] MUST meet the time-to-first-fix criteria as described in 7.3.3/C-1-2 and 7.3.3/C-1-6 for all other location requests (i.e requests which are not the first time ever or after 4+ days). The requirement 7.3.3/C-1-2 is typically met in vehicles without cellular network-based data connectivity, by using GNSS orbit predictions calculated on the receiver, or using the last known vehicle location along with the ability to dead reckon for at least 60 seconds with a position accuracy satisfying 7.3.3/C-1-3, or a combination of both.
- [7.3.4/A-4-3] MUST be able to report events up to a frequency of at least 1 Hz.
- SHOULD be in reference to true north.
- SHOULD be available even when the vehicle is still.
- SHOULD have a resolution of at least 1 degree.
- [7.4.3/A-0-1] MUST support Bluetooth and SHOULD support Bluetooth LE.
- [7.4.3/A-0-2] Android Automotive implementations MUST support the following Bluetooth profiles: Phone calling over Hands-Free Profile (HFP).
- [7.4.3/A-SR-1] Are STRONGLY RECOMMENDED to support Message Access Profile (MAP).
- [7.4.5/A] SHOULD include support for cellular network-based data connectivity.
- [7.4.5/A] MAY use the System API NetworkCapabilities#NET_CAPABILITY_OEM_PAID constant for networks that should be available to system apps.
- [7.4.10/A-0-1] MUST declare support for FEATURE_BROADCAST_RADIO .
- SHOULD include one or more exterior view cameras.
- [7.5/A-1-1] MUST NOT have exterior view cameras accessible via the Android Camera APIs, unless they comply with camera core requirements .
- [7.5/A-SR-1] Are STRONGLY RECOMMENDED not to rotate or horizontally mirror the camera preview.
- [7.5/A-SR-2] Are STRONGLY RECOMMENDED to have a resolution of at least 1.3 megapixels.
- SHOULD have either fixed-focus or EDOF (extended depth of field) hardware.
- MAY have either hardware auto-focus or software auto-focus implemented in the camera driver.
- [7.5/A-2-1] MUST NOT rotate or horizontally mirror the camera preview.
- MAY include one or more cameras that are available to third party applications.
- [7.5/A-3-1] MUST report the feature flag android.hardware.camera.any .
- [7.5/A-3-2] MUST not declare the camera as a system camera .
- MAY support external cameras described in section 7.5.3.
- MAY include features (such as auto-focus, etc.) available to rear-facing cameras as described in section 7.5.1.
- [7.5/A-SR-1] Are STRONGLY RECOMMENDED to include one or more world-facing cameras.
- MAY include one or more user-facing cameras.
- [7.5/A-SR-2] Are STRONGLY RECOMMENDED to support concurrent streaming of multiple cameras.
- [7.5/A-1-1] MUST be oriented so that the long dimension of the camera aligns with the X-Y plane of Android automotive sensor axes.
- [7.5/A-SR-3] Are STRONGLY RECOMMENDED to have either fixed-focus or EDOF (Extended Depth of Field) hardware.
- [7.5/A-1-2] MUST have the primary world-facing camera as the world-facing camera with the lowest camera ID.
- [7.5/A-2-1] The primary user-facing camera MUST be the user-facing camera with the lowest camera ID.
- MAY be oriented so that the long dimension of the camera aligns with the X-Y plane of Android automotive sensor axes.
- [7.5/A-3-1] MUST comply with the core camera requirements in section 7.5.
- [7.5/A-4-1] MUST be accessible via Extended View System service.
- [7.5/A-5-1] MUST NOT rotate or horizontally mirror the camera preview.
- [7.5/A-SR-4] Are STRONGLY RECOMMENDED to have a resolution of at least 1.3 megapixel.
- [7.5/A-6-1] MUST report the same Camera ID.
- [7.5/A-7-1] MUST implement such a camera API using android.hardware.camera2 API or Extended View System API.
- [7.6.1/A-0-1] MUST have at least 4 GB of non-volatile storage available for application private data (a.k.a. "/data" partition).
- [7.6.1/A] SHOULD format the data partition to offer improved performance and longevity on flash storage, for example using f2fs file-system.
- [7.6.1/A-SR-1] Are STRONGLY RECOMMENDED to reduce I/O overhead on operations performed on the external storage, for example by using SDCardFS .
- [7.6.1/A-2-1] The memory available to the kernel and userspace MUST be at least 816MB if any of the following densities are used: 280dpi or lower on small/normal screens
- [7.6.1/A-2-2] The memory available to the kernel and userspace MUST be at least 944MB if any of the following densities are used: xhdpi or higher on small/normal screens
- [7.6.1/A-2-3] The memory available to the kernel and userspace MUST be at least 1280MB if any of the following densities are used: 400dpi or higher on small/normal screens
- [7.6.1/A-2-4] The memory available to the kernel and userspace MUST be at least 1824MB if any of the following densities are used: 560dpi or higher on small/normal screens
- [7.7.1/A] SHOULD include a USB port supporting peripheral mode.
- [7.8.1/A-0-1] MUST include a microphone.
- [7.8.2/A-0-1] MUST have an audio output and declare android.hardware.audio.output .

### 2.5.2. Multimedia


### 2.5.3. Software

- [3/A-0-1] MUST declare the feature android.hardware.type.automotive .
- [3/A-0-2] MUST support uiMode = UI_MODE_TYPE_CAR .
- [3/A-0-3] MUST support all public APIs in the android.car.* namespace.
- [3/A-1-1] MUST NOT attach special privileges to system application's use of these properties, or prevent third-party applications from using these properties.
- [3/A-1-2] MUST NOT replicate a vehicle property that already exists in the SDK .
- [3.2.1/A-0-1] MUST support and enforce all permissions constants as documented by the Automotive Permission reference page .
- [3.2.3.1/A-0-1] MUST preload one or more applications or service components with an intent handler, for all the public intent filter patterns defined by the following application intents listed here .
- [3.4.1/A-0-1] MUST provide a complete implementation of the android.webkit.Webview API.
- [3.8/A-0-1] MUST NOT allow full secondary users who are not the current foreground user to launch activities and have access to UI on any displays.
- [3.8.3/A-0-1] MUST display notifications that use the Notification.CarExtender API when requested by third-party applications.
- [3.8.4/A-1-1] MUST use a short press of the push-to-talk button as the designated interaction to launch the user-selected assist app, in other words the app that implements VoiceInteractionService .
- [3.8.3.1/A-0-1] MUST correctly render resources as described in the Notifications on Automotive OS SDK documentation.
- [3.8.3.1/A-0-2] MUST display PLAY and MUTE for notification actions in the place of those provided through Notification.Builder.addAction()
- [3.8.3.1/A] SHOULD restrict the use of rich management tasks such as per-notification-channel controls. MAY use UI affordance per application to reduce controls.
- [3.9.3/A-1-1] MUST implement all of the User lifecycle properties INITIAL_USER_INFO, SWITCH_USER, CREATE_USER, REMOVE_USER .
- [3.14/A-0-1] MUST include a UI framework to support third-party apps using the media APIs as described in section 3.14.
- [3.14/A-0-2] MUST allow the user to safely interact with Media Applications while driving.
- [3.14/A-0-3] MUST support the CAR_INTENT_ACTION_MEDIA_TEMPLATE implicit Intent action with the CAR_EXTRA_MEDIA_PACKAGE extra.
- [3.14/A-0-4] MUST provide an affordance to navigate into a Media Application’s preference activity, but MUST only enable it when Car UX Restrictions are not in effect.
- [3.14/A-0-5] MUST display error messages set by Media Applications, and MUST support the optional extras ERROR_RESOLUTION_ACTION_LABEL and ERROR_RESOLUTION_ACTION_INTENT .
- [3.14/A-0-6] MUST support an in-app search affordance for apps that support searching.
- [3.14/A-0-7] MUST respect CONTENT_STYLE_BROWSABLE_HINT and CONTENT_STYLE_PLAYABLE_HINT definitions when displaying the MediaBrowser hierarchy.
- [3.14/A-1-1] MUST include media services and open them with the CAR_INTENT_ACTION_MEDIA_TEMPLATE intent.
- [3.8/A] MAY restrict the application requests to enter a full screen mode as described in immersive documentation .
- [3.8/A] MAY keep the status bar and the navigation bar visible at all times.
- [3.8/A] MAY restrict the application requests to change the colors behind the system UI elements, to ensure those elements are clearly visible at all times.

### 2.5.4. Performance and Power

- [8.2/A-0-1] MUST report the number of bytes read and written to non-volatile storage per each process's UID so the stats are available to developers through System API android.car.storagemonitoring.CarStorageMonitoringManager . The Android Open Source Project meets the requirement through the uid_sys_stats kernel module.
- [8.3/A-1-3] MUST support Garage Mode .
- [8.3/A] SHOULD be in Garage Mode for at least 15 minutes after every drive unless: The battery is drained.
- [8.4/A-0-1] MUST provide a per-component power profile that defines the current consumption value for each hardware component and the approximate battery drain caused by the components over time as documented in the Android Open Source Project site.
- [8.4/A-0-2] MUST report all power consumption values in milliampere hours (mAh).
- [8.4/A-0-3] MUST report CPU power consumption per each process's UID. The Android Open Source Project meets the requirement through the uid_cputime kernel module implementation.
- [8.4/A] SHOULD be attributed to the hardware component itself if unable to attribute hardware component power usage to an application.
- [8.4/A-0-4] MUST make this power usage available via the adb shell dumpsys batterystats shell command to the app developer.

### 2.5.5. Security Model

- [9.5/A-1-1] MUST NOT allow users to interact with nor switch into the Headless System User, except for device provisioning .
- [9.5/A-1-2] MUST switch into a Secondary User before BOOT_COMPLETED .
- [9.5/A-1-3] MUST support the ability to create a Guest User even when the maximum number of Users on a device has been reached.
- [9.8.2/A-1-1] MUST display the microphone indicator when an app is accessing audio data from the microphone, but not when the microphone is only accessed by HotwordDetectionService, SOURCE_HOTWORD, ContentCaptureService or apps holding the roles called out in section 9.1 with CDD identifier [C-4-X].
- [9.8.2/A-1-2] MUST not hide the microphone indicator for system apps that have visible user interfaces or direct user interaction.
- [9.8.2/A-2-1] MUST display the camera indicator when an app is accessing live camera data, but not when the camera is only being accessed by app(s) holding the roles as defined called out in Section 9.1 Permissions with CDD identifier [C-4-X] [C-3-X] .
- [9.8.2/A-2-2] MUST not hide the camera indicator for system apps that have visible user interfaces or direct user interaction.
- [9.8.2/A-2-3] MUST provide a user affordance to toggle the camera in the Settings app.
- [9.8.2/A-2-4] MUST display Recent and Active apps using camera as returned from PermissionManager.getIndicatorAppOpUsageData(), along with any attribution messages associated with them.
- [9/A-0-1] MUST declare the android.hardware.security.model.compatible feature.
- [9.11/A-0-1] MUST back up the keystore implementation with an isolated execution environment.
- [9.11/A-0-2] MUST have implementations of RSA, AES, ECDSA and HMAC cryptographic algorithms and MD5, SHA1, and SHA-2 family hash functions to properly support the Android Keystore system's supported algorithms in an area that is securely isolated from the code running on the kernel and above. Secure isolation MUST block all potential mechanisms by which kernel or userspace code might access the internal state of the isolated environment, including DMA. The upstream Android Open Source Project (AOSP) meets this requirement by using the Trusty implementation, but another ARM TrustZone-based solution or a third-party reviewed secure implementation of a proper hypervisor-based isolation are alternative options.
- [9.11/A-0-3] MUST perform the lock screen authentication in the isolated execution environment and only when successful, allow the authentication-bound keys to be used. Lock screen credentials MUST be stored in a way that allows only the isolated execution environment to perform lock screen authentication. The upstream Android Open Source Project provides the Gatekeeper Hardware Abstraction Layer (HAL) and Trusty, which can be used to satisfy this requirement.
- [9.11/A-0-4] MUST support key attestation where the attestation signing key is protected by secure hardware and signing is performed in secure hardware. The attestation signing keys MUST be shared across large enough number of devices to prevent the keys from being used as device identifiers. One way of meeting this requirement is to share the same attestation key unless at least 100,000 units of a given SKU are produced. If more than 100,000 units of an SKU are produced, a different key MAY be used for each 100,000 units.
- [9.14/A-0-1] MUST gatekeep messages from Android framework vehicle subsystems, e.g., allowlisting permitted message types and message sources.
- [9.14/A-0-2] MUST watchdog against denial of service attacks from the Android framework or third-party apps. This guards against malicious software flooding the vehicle network with traffic, which may lead to malfunctioning vehicle subsystems.

### 2.5.6. Developer Tools and Options Compatibility

- Perfetto [6.1/A-0-1] MUST expose a/system/bin/perfetto binary to the shell user which cmdline complies with the perfetto documentation .
- [6.1/A-0-2] The perfetto binary MUST accept as input a protobuf config that complies with the schema defined in the perfetto documentation .
- [6.1/A-0-3] The perfetto binary MUST write as output a protobuf trace that complies with the schema defined in the perfetto documentation .
- [6.1/A-0-4] MUST provide, through the perfetto binary, at least the data sources described in the perfetto documentation .

## 2.6. Tablet Requirements


### 2.6.1. Hardware

- [7.3.4/Tab-1-1] MUST be capable of measuring orientation changes up to 1000 degrees per second.
- [7.7.1/Tab] MAY implement the Android Open Accessory (AOA) API.

### 2.6.2. Security Model

- [9.5/T-1-1] MUST support restricted profiles, a feature that allows device owners to manage additional users and their capabilities on the device. With restricted profiles, device owners can quickly set up separate environments for additional users to work in, with the ability to manage finer-grained restrictions in the apps that are available in those environments.
- [9.5/T-2-1] MUST NOT support restricted profiles but MUST align with the AOSP implementation of controls to enable/disable other users from accessing the voice calls and SMS.

### 2.6.2. Software

- [3.2.3.1/Tab-0-1] MUST preload one or more applications or service components with an intent handler, for all the public intent filter patterns defined by the following application intents listed here .