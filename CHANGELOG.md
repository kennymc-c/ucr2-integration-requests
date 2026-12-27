# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.14.1] - 2026-12-27

### Added

- Added a fire and forget mode setting to decide which http status codes should additionally be ignored. In previous versions only timeouts and connection errors could be ignored which is still the default setting
- Added a validation for the json and headers parameters of HTTP request commands in custom entity configurations. Both have to be mappings. Strings and lists are rejected when saving the configuration
  - A quoted mapping (e.g. headers: "{'Content-Type': 'application/json'}") is automatically converted into a mapping and a warning is shown in the integration log. Existing configurations are only checked and converted when a changed configuration is saved in the setup

### Fixed

- Fixed command specific fire and forget parameters in custom entities configuration causing an exception
- Reduced the maximum command timeout from 30 to 10 seconds as this is how long the remote core waits for a command response

### Changed

- Updated pyyaml to 6.0.5

## [0.14.0] - 2026-12-09

### Added

- Added support for number entities in custom entity YAML configurations
  - More details and examples have been added to the Readme file ([Numbers](/README.md#numbers)))
  - Requires firmware 2.13.0
- Added power state handling for custom remote entities when using the *send command (sequence)* commands with valid power command names (on, off, toggle)
  - This can be useful if you need to combine power commands with the build-in remote entity command parameters (repeat, delay and hold)

### Fixed

- HTTP response bodies are now logged for all status codes, including non-200 responses and errors.
- Revised Readme file

### Changed

- Use `--strip` pyinstaller option to reduce the integration archive filesize from 27.4 MB to 16.4 MB
- Updated ucapi to 0.8.0
- Updated pyyaml to 6.0.4
- Updated actions in build workflow
- Updated pyinstaller build image to 0.8.1

## [0.13.0] - 2026-08-24

### ⚠️ Breaking

- **Important**: All custom entities (remotes and selects) whose **names contain characters other than the following must be assigned a new entity id** and will therefore be treated as new entities. As a result, they must be **remapped in activities and macros**.
  - `a-z`
  - `A-Z`
  - `0-9`
  - `_`
  - `-`
  - `.`
- If you have such custom entities, first **remove them from the configured entities list**, then **re-run the configuration** and don't change anything in the custom entities configuration
- Custom entity *names* can still contain any special characters. This breaking change only affects existing custom entities created with earlier versions of this integration

### Fixed

- Fixed custom entity id creation. In earlier versions special characters were included in the id and some characters like forward slashes could cause "resource not found" errors when triggering any command

## [0.12.0] - 2026-08-09

### ⚠️ Breaking

- Renamed wake-on-lan parameters `ip_address` to `host` and `address_family` to `family` due to changes in the `pywakeonlan` Python library

### Added

- Automatically replace curly/smart quotes from rich text sources with straight quotes that may have been unintentionally/unknowingly copy/pasted in the source parameter field of http request and text over tcp media player entities
  - If a quote has been replaced a warning is shown in the integration log
- Simplified `family` wake-on-lan parameter values: You can now also use `4` for ipv4 and `6` for ipv6 in addition to the rather unknown Python-specific `socket.AddressFamily` integers `2` and `10` for ip address families
  - If `family` is not specified, it's chosen automatically between IPv4 and IPv6

### Changed

- Optimized check if the integration is running on the remote as a custom integration
- Using arm64 native runner for a faster build workflow
- Updated checkout action in build workflow to v7.0.1
- Updated pywakeonlan Python library to 4.0.0
- Updated pyinstaller build image to 0.7.0
- Pinned action versions in build workflow

## [0.11.0] - 2026-05-28

*With firmware 2.9.3 or newer you can now finally update all custom integrations through the web configurator without having to delete the integration first and re-adding all entities on your profile pages. See [Updating](/README.md#updating).*

### Added

- Added expected ok and error response regular expression parameters for text over tcp commands to define what response should trigger an a successful or command or an error on the remote ([Expected ok & error response parameters](/README.md#expected-ok--error-response-matching))
- Added support for SecureOn Wake-on-LAN hex passwords by separating the address and password with a slash (`00:00:1c:ab:cd:ef/aa:bb:cc:dd:ee:ff`)
  - This has been added as the pywakeonlan library now supports this feature. Please report any issues as I don't own any supported device/NIC
- Added a German translation for internal sensor status messages (e.g. no match found for regex in response sensors)
  - After changing the language on the remote the integration needs to be re-connected or the integration/remote needs to be restarted to be able to use the new language
- Added a default custom icon and description to all media player entities and a description for all sensor and select entities

### Changed

- Updated requests Python library to 2.34.2
- Updated pywakeonlan Python library to 3.3.0
- Updated ucapi Python library to 0.7.0
- Updated pyinstaller build image to 0.6.0

## [0.10.2] - 2026-03-20

### Fixed

- Fixed crash after restart if title case option for custom select entity options was enabled

## [0.10.1] - 2026-03-11

### Added

- Added a custom select entities option to convert all select entity options to a title cased variant and replace underscores with spaces (RECEIVER_INPUT_1 -> Receiver Input 1)
- Added a custom select entities option to define a displayname for each option ([#12](https://github.com/kennymc-c/ucr2-integration-requests/issues/12))

### Fixed

- Fixed an issue where the custom entity configuration validation was failing if a simple command name is corrected to follow the name pattern but the uncorrected name was not used for select entity options validation

## [0.10.0] - 2026-02-28

### ⚠️ Breaking

- Removed http response from media player media_title attribute as sensors can be added to activities since firmware 2.7.2. Please use the http response sensor instead

### Added

- Added a `Selects` configuration option for custom entities to create select entities with different simple commands from that entity ([#11](https://github.com/kennymc-c/ucr2-integration-requests/issues/11))
  - Examples are included in the updated default configuration file
  - This requires firmware 2.8.3 or newer to support select entities
- Added a text over TCP response sensor including the same regular expression settings as the existing http response sensor

### Fixed

- Fixed a missing custom entity configuration validation error when only on or off was used as a feature. They always have to be used together and not separately
  - This resulted in entities being defined with an invalid feature flag and therefore not showing any on or off command in the commands list
- Fixed an issue with new, updated and removed custom entity commands not updated in the entity definition without a restart and removing/re-adding the entity
- Removed line breaks and tabs from response sensor values to show more text

### Changed

- Improved log level filters when running under systemd like on the remote
- Updated UC r2-pyinstaller image in build workflow to 3.11.13-0.5.0
- Updated ucapi Python library to 0.5.2
- Updated upload/download build actions

## [0.9.0] - 2026-01-06

### Fixed

- Improved performance with bigger custom entity configurations
- Fixed unavailable entity state after pressing and holding a button as reported in [#8](https://github.com/kennymc-c/ucr2-integration-requests/issues/8) due to an updated ucapi library

### Added

- Text over TCP: Added `response_wait` as command parameters to decide individually for each command whether the integration should wait for a response and ignore the global setting. Possible values are `true` and `false`
- Added debug log messages for websocket connect/disconnect events

### Changed

- Updated GitHub actions in build workflow
- Updated UC Python library to 0.5.1

## [0.8.8] - 2025-10-19

### Fixed

- Custom Entities: Fixed non working command sequence command

## [0.8.7] - 2025-10-17

### Fixes

- Custom Entities/HTTP Requests: Fixed a bug which deleted the url parameter of a remote entity http request command with repeat > 1 after the first round
  - Solves #8

### Changed

- If no custom entities (example) config can be found at startup the driver will be stopped just liked when no general configuration file can be found after the first time setup

## [0.8.6] - 2025-10-06

### Fixed

- Text over TCP: Fixed decoding in log messages if binary data is returned

## Added

- Text over TCP: Added a command specific timeout parameter which overrides the global text over tcp timeout: `address=192.168.1.1.1:12345, text="Hello World", timeout=5`)

## [0.8.5] - 2025-09-27

### Fixed

- Custom Entities: Fixed a bug with integer variables

### Added

- Added a check if the source, command or command sequence parameter is empty and return a bad request error

### Changed

- Updated pyyaml to 6.0.3

## [0.8.4] - 2025-09-24

### Added

- Text over TCP: Added support for sending raw binary data without utf-8 encoding. Binary data has to be written as hex bytes (`0x00`), words (`0x0000`), double words or longer values (e.g. `192.168.1.1:1234, "raw=0x68 0x65 0x6C 0x6C 0x6F 0x20 0x77 0x6F 0x72 0x6C 0x64"`). The `0x` prefix is optional.

## [0.8.3] - 2025-09-21

### Added

- Text over TCP: Added a setting to choose a command terminator character for text over tcp commands
  - The default terminator will be \n (new line) to not break existing configurations as this has been hard coded in previous versions
- Wake-on-LAN: Added support for no and dots (.) as separators for mac addresses as they can also be used with the Python wakeonlan library

### Changed

- ⚠️ Important: This integration now requires firmware 2.6.9 or newer when running as a custom integration on the remote as this fixes an issue with the custom entities configuration
- Updated UC Python library to 0.3.2
- Updated pyinstaller build image to 3.11.13-0.4.0

### Fixed

- Fixed an issue where there currently set http response no match option was not used as the default dropdown item in the advanced setup
- Fixed manual build instructions in Readme and align with the actual Github build workflow

## [0.8.2] - 2025-08-23

### Fixed

- Custom Entities: Fixed resource not found error with multiple entities in a configuration

### Changed

- Custom Entities: Only update power state if the command was successful

## [0.8.1] - 2025-08-22

### Fixed

- Custom Entities: Fixed issues with send command and send command sequence

## [0.8.0] - 2025-08-20

### Breaking

- Removed the legacy syntax. Please use the current syntax that was introduced with 0.6.0 or the new custom entities (see below)

### Added

- Added a custom entities configuration. This allows you to add remote entities with pre-defined commands and power state handling
  - More details can be found here: [Custom Entities](/README.md#4---custom-entities)

### Changed

- Improved handling of updating attributes for entities that have not been added as configured entities
- Updated python requests module dependency to 2.32.5

## [0.7.4] - 2025-07-24

### Fixed

- Fixed non working WoL parameters

### Changed

- Updated python requests module dependency to 2.32.4

## [0.7.3] - 2025-05-15

### Fixed

- Automatically close connection for text over TCP entity after the command has been send

### Added

- Added an text over tcp option to decide if a response message should be awaited. If the server doesn't send any response this should be deactivated to prevent potential timeouts

### Changed

- Updated pyinstaller build image to r2-pyinstaller:3.11.12-0.3.0
- Updated dependencies

## [0.7.2] - 2025-04-04

### Fixed

- Changed handling of an exception that could occur if the http response sensor was never added as a configured entity. Instead of an exception now only an info log message is shown.

### Added

- Added an option to change what should be shown in the http response sensor and media player title if no match has been found for the configured regular expression

## [0.7.1] - 2025-03-16

### Changed

- Http request responses are now also used for the media_title attribute of the associated request method's media player entity. This allows you to add a media player widget to an activity and see the response within an activity because you can't add sensors to activities as there's no widget for them.

## [0.7.0] - 2025-03-08

### Added

- Added a sensor entity to show the http request server response message. For more infos see: [Server response sensor entity](/README.md#server-response-sensor-entity)
  
### Changed

- Changed the default integration icon from uc:integration to uc:webhook. This new icon is only available from firmware 2.2.0 or newer
- Translated some default entity names

## [0.6.0] - 2025-01-04

### Breaking changes

- HTTP requests entities can now be used with most parameters and the same syntax as the Python Requests module. This simplifies the usage and adds the possibility of e.g. adding more complex json payload or custom headers (e.g. for server authentication). More infos and examples can be found here: [Additional http requests parameters](/README.md#additional-command-parameters)
  - The previous syntax by using separator characters (§, | etc) is now called legacy syntax and can still be used by activating the legacy syntax option in the advanced setup which is off by default. Please keep in mind that the use of the legacy syntax will be removed in a future version

### Added

- The global settings for Fire and forget mode and timeouts for HTTP requests can now be overwritten as a parameter in each http request command. E.g. use ffg=True to only activate fire and forget for a specific command.

## [0.5.2] - 2024-12-25

### Fixed

- Fixed 1 second delay between consecutive http request commands
- Temporarily fixed a problem with the new web configurator via a workaround where all entities wrongly had the status "Unavailable" by adding an State:On attribute to the entity definitions, although they should actually be stateless
  - After a first time setup you may still need to click on the toggle button in the entity editor in each entity to switch to the correct On state.
  - All issues have been reported to UC as a bug as even stateless entities like these have a state shown in the new configurator and can be toggled even if they don't support this feature and only On/Off state attributes ([Issue 422](https://github.com/unfoldedcircle/feature-and-bug-tracker/issues/422))

## [0.5.1] - 2024-12-18

### Added

- Text over TCP: Added support for C++ and hex style control characters to e.g. add a new line, tab or a carriage return
  - C++ style characters can be escaped with a single additional backslash (e.g. \\\n)
  - Hex style characters can be escaped with "0\\\\\\" (e.g. 0\\\\\\0x09)

## [0.5.0] - 2024-12-15

### Added

- Added text over TCP entity. This protocol is used by some home automation systems, IoT devices or tools like [win-remote-control](https://github.com/moefh/win-remote-control)
  - Example: 192.168.1.1:1234, "Hello World"
- Option to change the default http requests user agent in the advanced setup settings

## [0.4.0] - 2024-11-07

### Added

- Send wake-on-lan magic packets to multiple addresses by separating them with a comma
- Support for all parameters from [pywakeonlan](https://github.com/remcohaszing/pywakeonlan) (interface, port, ip_address)
  - Example: XX:XX:XX:XX:XX:XX,interface=192.168.1.101

## [0.3.1] - 2024-10-19

### Added

- Ignore http requests timeout errors if fire and forget mode is active

### Changed

- Run http requests commands asynchronous in a separate thread to prevent potential websocket heartbeat timeouts if the server takes longer to respond

## [0.3.0] - 2024-09-20

### Breaking changes

- **🎉 This integration can now also run on the remote. From now on each release will have a tar.gz file attached that can be installed on the remote** (see [Run on the remote as a custom integration driver](/README.md#Run-on-the-remote-as-a-custom-integration-driver))
  - ⚠️ Running custom integrations on the remote is currently only available in beta firmware releases and requires version 1.9.2 or newer. Please keep in mind that due to the beta status there are missing firmware features that require workarounds (see link above) and that changes in future beta updates may temporarily or permanently break the functionality of this integration as a custom integration. Please wait until custom integrations are available in stable firmware releases if you don't want to take these risks.
- When running as an external integration driver the working directory when starting driver.py should now be the root of the repository. The path in docker-entry.sh has been adjusted. The configuration json file is therefore now created in the root of the integration directory. Existing users have to move config.json from the intg-requests directory

### Added

- Support for HTTP delete and head requests
- Support for adding json or xml payload data to a http request (see [Adding payload data](/README.md#adding-payload-data))
- Added an option to ignore HTTP requests errors and always return a OK/200 status code to the remote. Helpful if the server doesn't send any response or closes the connection after a command is received (fire and forget). The error message will still be logged but at debug instead of error level
- The wake-on-lan entity now supports an ipv4/v6 address or a hostname (ipv4 only) as a parameter when running as an external integration
  - This feature is not supported when running the integration on the remote due to sandbox limitations
  - Discover the mac address from an ip address or a hostname may not work on all systems. Please refer to the [getmac supported platforms](https://github.com/GhostofGoes/getmac?tab=readme-ov-file#platforms-currently-supported). Docker containers need to be run in the host network (`--net=host`)
- Add build.yml Github action to automatically build a self-contained binary of the integration and create a release draft with the current driver version as a tag/name

### Changed

- Due to the custom integration driver upload feature setup.json has been renamed to driver.json and moved to the root of the repository
- Add custom user agent for http requests (uc-intg-requests)
- Corrected the semantic version scheme in driver.json (x.x to x.x.x)

## [0.2-beta] - 2024-06-26

### Breaking changes

- This integration now uses a configuration file to store the setup state and advanced settings (see below). Existing users therefore need to run the integration setup again to create this file. Just open the integration settings and click on "Start integration setup". You don't need to enter the advanced settings.

### Added

- Added a more granular http status code response handling
- Added optional parameter to send form data in the request body as key/value pairs (see README)
- Added optional custom global entity-independent timeout and ssl verify options in the integration setup. For self signed ssl certificates to work the ssl verify option needs to be deactivated.

### Changed

- Only return an error response to the remote if the http response code is in the 400 or 500 range. Otherwise display the status code in the integration log if it's not 200/Ok

## [0.1-beta] - 2024-04-27

### Added

- First release which supports http get, post, put, patch and wake on lan
