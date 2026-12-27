# A network multi-tool integration for Unfolded Circle Remote devices <!-- omit in toc -->

## ⚠️ Disclaimer ⚠️  <!-- omit in toc -->

This software may contain bugs that could affect system stability. Please use it at your own risk!

## <!-- omit in toc -->

This integration supports Unfolded Circle Remote devices running [Unfolded OS](https://www.unfoldedcircle.com/unfolded-os), including Remote Two and [Remote 3](https://www.unfoldedcircle.com). It can send HTTP requests, Wake-on-LAN magic packets, and text over TCP.

The integration uses [uc-integration-api](https://github.com/aitatoi/integration-python-library), [requests](https://github.com/psf/requests), [pywakeonlan](https://github.com/remcohaszing/pywakeonlan), [getmac](https://github.com/GhostofGoes/getmac), and [PyYAML](https://github.com/yaml/pyyaml).

- [Supported entity features](#supported-entity-features)
- [Configuration](#configuration)
- [Usage](#usage)
  - [1 - Wake-on-LAN](#1---wake-on-lan)
    - [Supported parameters](#supported-parameters)
  - [2 - HTTP requests](#2---http-requests)
    - [Expected HTTP response status codes](#expected-http-response-status-codes)
    - [Additional command parameters](#additional-command-parameters)
    - [SSL verification \& fire-and-forget mode](#ssl-verification--fire-and-forget-mode)
    - [Use-case examples](#use-case-examples)
    - [Response sensor entity](#response-sensor-entity)
  - [3 - Text over TCP](#3---text-over-tcp)
    - [Wait for a response message](#wait-for-a-response-message)
    - [Control characters](#control-characters)
      - [Escaping](#escaping)
    - [Sending raw data](#sending-raw-data)
    - [Response handling](#response-handling)
      - [Response sensor entity](#response-sensor-entity-1)
      - [Expected OK \& error response matching](#expected-ok--error-response-matching)
  - [4 - Custom Entities (Remote, Select \& Number)](#4---custom-entities-remote-select--number)
    - [Selects](#selects)
    - [Numbers](#numbers)
    - [⚠️ Important](#️-important)
    - [Example YAML configuration](#example-yaml-configuration)
    - [Community configuration files](#community-configuration-files)
    - [Using variables](#using-variables)
      - [Example](#example)
- [Installation](#installation)
  - [Run on the remote as a custom integration driver](#run-on-the-remote-as-a-custom-integration-driver)
    - [Limitations / Disclaimer](#limitations--disclaimer)
    - [1 - Download integration driver](#1---download-integration-driver)
    - [2 - Upload \& installation](#2---upload--installation)
      - [Upload in Web Configurator](#upload-in-web-configurator)
      - [Alternative: Upload via Core API or third-party tools](#alternative-upload-via-core-api-or-third-party-tools)
    - [Updating](#updating)
  - [Run on a separate device as an external integration driver](#run-on-a-separate-device-as-an-external-integration-driver)
    - [Bare metal/VM](#bare-metalvm)
      - [Requirements](#requirements)
      - [Start the integration](#start-the-integration)
    - [Docker container](#docker-container)
- [Build](#build)
  - [Build distribution binary](#build-distribution-binary)
    - [x86-64 Linux](#x86-64-linux)
    - [aarch64 Linux / Mac](#aarch64-linux--mac)
  - [Create tar.gz archive](#create-targz-archive)
- [Versioning](#versioning)
- [Changelog](#changelog)
- [Contributions](#contributions)
- [License](#license)

## Supported entity features

- Send HTTP GET, POST, PATCH, PUT, DELETE, and HEAD requests to a specified URL.
  - Configure [additional command parameters](#additional-command-parameters).
  - Treat exceptions raised while making an HTTP request or specific status codes as fire-and-forget and return a 200 OK status to the Remote.
    - This is useful when a server times out, sends no response or an unusual status code, or closes the connection after receiving a command.
- Send Wake-on-LAN magic packets to one or more MAC addresses, IP addresses (IPv4 or IPv6), or hostnames (IPv4 only).
  - [Supported parameters](#supported-parameters)
  - Discover a MAC address from an IP address or hostname.
    - This is not supported when the integration runs on the Remote because of sandbox limitations. It may also be unavailable on some systems; see [getmac supported platforms](https://github.com/GhostofGoes/getmac?tab=readme-ov-file#platforms-currently-supported).
- Send text over TCP.
  - This can be used with some home automation systems, tools such as [win-remote-control](https://github.com/moefh/win-remote-control), or protocols such as PJLink, supported by many projector brands including JVC, Epson, and Optoma.
  - C++-style and hexadecimal control characters are supported, including newlines, carriage returns, and tabs.
  - Change the default timeout in the advanced setup settings.

## Configuration

Enable advanced settings during setup to configure timeouts and other entity-related options (see [Usage](#usage)). You can reopen setup from the integration settings to change these options after adding entities to the Remote.

For HTTP requests, you can temporarily override settings for an individual command by adding [additional command parameters](#additional-command-parameters).

## Usage

The integration exposes a media player entity for each supported command. These entities support only the source feature. After adding an input-source command to an activity, macro, user interface, or button mapping, enter the required data in the source field.

The following video demonstrates the workflow using the text-over-TCP entity:

https://github.com/user-attachments/assets/fb795db5-8f1f-4601-8e21-0f69d1a57e4d

You can also configure custom entities with simple commands and separate on, off, and toggle commands that update the entity state. See [Custom Entities](#4---custom-entities-remote-select--number) for details.

### 1 - Wake-on-LAN

Enter a MAC address, IP address (IPv4 or IPv6; optionally specify the address family with the `family` parameter), or hostname. Separate multiple addresses with commas. MAC addresses can use colons (`:`), hyphens (`-`), dots (`.`), or no separators.

*Note: When the integration runs on the Remote as a custom integration, only MAC addresses are supported because of sandbox limitations.*

#### Supported parameters

All [pywakeonlan](https://github.com/remcohaszing/pywakeonlan) parameters are supported: `interface`, `port`, `host`, and `family`. Write them as `parameter=value` and separate multiple parameters with commas. In addition to the Python-specific `socket.AddressFamily` values `2` and `10`, `family` accepts `4` for IPv4 and `6` for IPv6.

You can also specify a [SecureOn](https://en.wikipedia.org/wiki/Wake-on-LAN#Unauthorized_access) hexadecimal password by separating it from the MAC address with a slash, for example: `00:00:1c:ab:cd:ef/aa:bb:cc:dd:ee:ff`.

### 2 - HTTP requests

Enter the URL, including `http://` or `https://`. You can add optional parameters as described below.

#### Expected HTTP response status codes

The server should respond with a 1xx, 2xx, or 3xx HTTP status code. If the response body is not empty, it is shown in the integration log. A 4xx or 5xx response causes the command to fail on the Remote; the error message and status code are logged.

In fire-and-forget mode (see below), the Remote always receives a 200 OK status code in case of a timeout or a connection error and optionally specific http status code groups.

#### Additional command parameters

Most parameters from the Python `requests` module are supported, including `timeout`, `verify`, `data`, `json`, and `headers` (see the [requests parameter reference](https://requests.readthedocs.io/en/latest/api/#requests.request)). Not all parameters have been tested with this integration. Write them as `parameter=value` and separate multiple parameters with commas. Timeouts longer than 10 seconds won't work as the remote core has a hard coded timeout of 10 seconds for a command response.

When adding parameters, specify the URL with the `url` parameter. If a parameter value contains commas (`,`), equal signs (`=`), or quotation marks (`"` or `'`), enclose the value in double quotes and use single quotes inside it (see the [examples](#use-case-examples) below).

#### SSL verification & fire-and-forget mode

For a self-signed SSL certificate, disable certificate verification globally in the advanced setup or temporarily for an individual command with `verify=False`.

To enable a global fire-and-forget mode, enable the option in the integration setup or add `ffg=True` to a command. If making the request raises an exception, such as a timeout or connection error, the Remote receives a 200 OK status and the exception is logged at DEBUG level. HTTP responses with 4xx or 5xx status codes are still returned as errors and logged at ERROR level by default. To also ignore these status codes you can change the global fire-and-forget mode in the integration setup or add a `ffg_mode=4xx`, `ffg_mode=5xx` or `ffg_mode=4xx_5xx` parameter to a command.

#### Use-case examples

*Note: Write Boolean values in JSON data using Python capitalization (`True` or `False`). The integration converts them to valid lowercase JSON Booleans.*

| Use Case                     | Parameters     | Example                                                      |
|-----------------------------------|---------------|--------------------------------------------------------------|
| Use a different timeout and enable fire-and-forget mode | `timeout` and `ffg` | `url="https://httpbin.org/get", timeout=5, ffg=True` |
| Add form data | `data` | `url="https://httpbin.org/post", data="key1=value1,key2=value2"` |
| Add JSON data (content type is set automatically) | `json` | `url="https://httpbin.org/post", json="{'key1':'value1','key2':'value2'}"` |
| Add XML data | `data` and `headers` | `url="https://httpbin.org/post", data="<Tests Id='01'><Test TestId='01'><Name>Command name</Name></Test></Tests>", headers="{'Content-Type':'application/xml'}"` |

#### Response sensor entity

The integration provides a sensor entity that displays the response body from the most recent HTTP request. If you have not added the sensor as a configured entity in the web configurator, an informational message appears in the integration log.

Use a regular expression configured in the advanced setup to extract part of the response. Tools such as [regex101.com](https://regex101.com) can help you create and test expressions. By default, the full response is used if no expression is configured or no match is found. You can instead configure the integration to return an empty response or an error when there is no match.

### 3 - Text over TCP

Text over TCP works with some home automation systems, tools such as [win-remote-control](https://github.com/moefh/win-remote-control), and protocols such as [PJLink](https://pjlink.jbmia.or.jp/english/index.html), which is used by many projectors from brands including JVC, Epson, and Optoma. You can set a command-specific timeout to override the global text-over-TCP timeout. Timeouts longer than 10 seconds won't work as the remote core has a hard coded timeout of 10 seconds for a command response.

- Generic example: `192.168.1.1:1234, "Hello World"`
- PJLink power-on example: `192.168.1.1:4352, "%1POWR 1\r"`
  - See the [PJLink command descriptions](https://pjlink.jbmia.or.jp/english/data_cl2/PJLink_5-1.pdf), starting on page 17.
- Command-specific timeout: `address=192.168.1.1:12345, text="Hello World", timeout=5`

#### Wait for a response message

By default, the integration waits for a response from the server or device. If no response arrives within the configured timeout, the command fails. If your device does not send responses, disable response waiting in the advanced settings; the connection will then close immediately after the message is sent. You can also override the global setting for an individual command with `response_wait=false` or `response_wait=true`.

#### Control characters

Use C++-style or hexadecimal control characters to add a newline (`\n` or `0x0A`), tab (`\t` or `0x09`), or carriage return (`\r` or `0x0D`). The advanced setup also lets you append a terminator character to every command.

##### Escaping

- Escape C++-style characters with an additional backslash, for example `\\n`.
- Escape hexadecimal characters with `0\\\`, for example `0\\\0x09`.

#### Sending raw data

Prefix a message with `raw=` to send binary data instead of UTF-8 text. Write the data as hexadecimal bytes (`0x00`), words (`0x0000`), double words, or longer values. For example: `192.168.1.1:1234, "raw=0x68 0x65 0x6C 0x6C 0x6F 0x20 0x77 0x6F 0x72 0x6C 0x64"`. The `0x` prefix is optional. The configured command terminator is not added to raw data.

#### Response handling

##### Response sensor entity

The integration provides a sensor entity that displays the response from the most recent text-over-TCP command. If you have not added the sensor as a configured entity in the web configurator, an informational message appears in the integration log.

Use a regular expression configured in the advanced setup to extract part of the response. Tools such as [regex101.com](https://regex101.com) can help you create and test expressions. By default, the full response is used if no expression is configured or no match is found. You can instead configure the integration to return an empty response or an error when there is no match.

##### Expected OK & error response matching

By default, every response is treated as a successful command. To classify responses explicitly, set regular expressions with the `response_ok` and `response_error` parameters. A match for `response_ok` returns an OK status to the Remote; a match for `response_error` returns a server error. If both expressions match, the response is treated as a success.

For custom entities, you can define `tcp_response_ok` and `tcp_response_error` at the entity level, alongside `Features`, `Simple Commands`, and `Selects`. These expressions apply to all text-over-TCP commands for that entity, so you do not need to configure them for each command. Enclose regular expressions in single quotes.

```yaml
Entity1:
  Features:
    ...
  Simple Commands:
    ...
  Selects:
    ...
  tcp_response_ok: '.*OK'
  tcp_response_error: 'ERROR|FAIL'
```

### 4 - Custom Entities (Remote, Select & Number)

Configure custom entities during integration setup to create a Remote entity for each device, with predefined simple commands, on/off/toggle commands, and optional select or number entities.

The YAML configuration defines each entity's features (on, off, and toggle), optional simple commands, and select or number entities. Each command can use any command type supported by this integration and can include additional parameters. See the example below.

Indent YAML with spaces. Because the web configurator does not accept tabs, use two spaces per indentation level or paste the configuration from a text editor. Simple command names can be up to 20 characters and may contain letters, numbers, and `/_.:+#*°@%()?-`. Names are automatically converted to uppercase and shortened if necessary; unsupported characters are replaced with underscores (`_`) to meet Remote command-name requirements.

**Tip:** Simple command names that follow the [Remote entity command patterns](https://github.com/unfoldedcircle/core-api/blob/main/doc/entities/entity_remote.md#command-name-patterns) are more likely to map automatically to matching buttons or be grouped with similar commands in the Remote UI.

#### Selects

Each select option must match the name of a simple command. You can enable automatic title-casing and underscore replacement (for example, `RECEIVER_INPUT_1` becomes `Receiver Input 1`) or set a display name for each option. After a restart, each select entity resets to the first command.

#### Numbers

Number entities are configured under `Numbers` with a required `set_cmd` and an optional `get_cmd`. Both commands use the same parameters as simple commands. Unless `readable` is `false`, the integration runs `get_cmd` when the entity is subscribed and before each `increment` or `decrement`. If that read fails, the command is not sent. A `get_cmd` cannot be configured when `readable` is `false`. Without `get_cmd`, the initial value remains unset until a successful `set_cmd` when value reporting is enabled.

`${value}` is replaced by the value requested by the Remote, or by the calculated value for `increment` and `decrement`. It can be used recursively in `set_cmd.Parameter`; a value consisting only of `${value}` remains numeric. Use `value_regex` to extract a number from a response that contains other text. Without a regex, the response must be a number. If a successful `set_cmd` returns an empty or non-numeric response and no regex is configured, the requested value is used instead. If a configured regex fails to extract a valid number, the command returns an error and the value is not updated. Parsed response values must be within `min` and `max`, and match `step` relative to `min` (or 0 if unset).

Set `readable: false` to disable updates to the number's `value` attribute; `get_cmd` must then be omitted, and value updates after `set_cmd` are suppressed. For other supported number options and their defaults, see the [Core API number entity documentation](https://github.com/unfoldedcircle/core-api/blob/main/doc/entities/entity_number.md#options). Transition support is configured separately with `transition: true` (default: `false`) and requires `${duration}` in `set_cmd.Parameter`.

#### ⚠️ Important

- Quote the `On` and `Off` feature names; otherwise, YAML may interpret them as Boolean values.
- Quote command parameters or names that contain special characters (such as regular-expression syntax) or YAML values such as `true`, `false`, `yes`, `no`, `on`, `off`, or `null`.
- Configure `On` and `Off` together; do not use either feature on its own.
- Removing an entity or select entity from the YAML does not remove it from the Remote's configured entity list. Remove it manually, or before updating the configuration. Otherwise, the removed entity may appear as unavailable after the Remote or integration restarts.

#### Example YAML configuration

```yaml
Entity1:
  Features:
    'Off':
      Type: get
      Parameter: https://192.168.1.102/api/commands/off
    'On':
      Type: wol
      Parameter:
        address:
        - ec:bd:d4:01:e9:39
        - 88:59:b7:25:b9:a5
        port: 12345
        interface: 192.168.1.1
    Toggle:
      Type: get
      Parameter: https://192.168.1.102/api/commands/toggle
  Simple Commands:
    INPUT_1:
      Type: post
      Parameter:
        url: https://httpbin.org/post
        json:
          command: input
          number: 1
    MENU:
      Type: tcp-text
      Parameter:
        address: 192.168.1.101:12345
        text: raw=0xDF 0xAD 0xBE 0xEF 0x00 0xFF
        timeout: 7
    INPUT_2:
      Type: post
      Parameter:
        url: https://httpbin.org/post
        json:
          command: input
          number: 2
  Selects:
    Inputs:
    - INPUT_1: Video Input 1
    - INPUT_2
  Numbers:
    Brightness:
      set_cmd:
        Type: post
        Parameter:
          url: http://192.168.1.103/api/commands
          json:
            brightness: ${value}
            duration: ${duration}
        value_regex: '"json"\s*:\s*\{\s*"brightness"\s*:\s*([0-9]+(?:\.[0-9]+)?)'
      get_cmd:
        Type: get
        Parameter: http://192.168.1.103/api/get?brightness
      options:
        min: 0
        max: 100
        step: 1
        unit: "%"
      transition: true
```

#### Community configuration files

Community members have shared custom entity configurations on the [Unfolded Circle Discord server](https://unfoled.chat):

- [Sony Bravia TVs](https://discord.com/channels/553671366411288576/1233775059575767172/1447149559963848784)
- [Dune HD 8K](https://discord.com/channels/553671366411288576/1233775059575767172/1511290721125011556)
- [PJLink (only HDMI 1/2 and ON/OFF)](https://discord.com/channels/553671366411288576/1233775059575767172/1511622978784329781)
- [Pioneer BDP450](https://discord.com/channels/553671366411288576/1233775059575767172/1512899747206398013)

#### Using variables

To make your configuration reusable, define variables in the `_vars` block and reference them with `${variable_name}`.

##### Example

```yaml
_vars:
  entity1_api_url: http://192.168.1.101/api/commands

Entity1:
  Features:
    'Off':
      Type: get
      Parameter: ${entity1_api_url}/off
```

## Installation

### Run on the remote as a custom integration driver

#### Limitations / Disclaimer

*⚠️ This integration requires firmware version 2.13.0 or later. Remote Two firmware versions later than 1.7.14 currently require beta updates to be enabled.*

#### 1 - Download integration driver

Download the `uc-intg-requests-x.x.x-aarch64.tar.gz` archive from the assets section of the [latest release](https://github.com/kennymc-c/ucr2-integration-requests/releases/latest).

#### 2 - Upload & installation

##### Upload in Web Configurator

Since firmware version 2.2.0, you can upload custom integrations through the web configurator. Open *Integrations*, select *Add new/Install custom* in the upper-right corner, and choose the downloaded `.tar.gz` file. Do not unpack the archive before uploading it. Some operating systems hide file extensions by default; disable that setting if needed.

##### Alternative: Upload via Core API or third-party tools

```shell
curl --location "http://$IP/api/intg/install" \
--user "web-configurator:$PIN" \
--form "file=@uc-intg-requests-$VERSION-aarch64.tar.gz"
```

You can also install the integration through the Core API interface at `http://<Remote-IP>/doc/core-rest`. Select **Authorize** and sign in with username `web-configurator` and your PIN. Then find `POST /intg/install`, select **Try it out**, choose the archive, and select **Execute**.

Alternatively, use the unofficial [UC Remote Toolkit](https://github.com/albaintor/UC-Remote-Two-Toolkit).

#### Updating

Since firmware version 2.9.3, the web configurator includes an update option. Open *Integrations*, select *Add new/Install custom* in the upper-right corner, and select *Update installed integration* before uploading the new version.

### Run on a separate device as an external integration driver

#### Bare metal/VM

##### Requirements

- Python 3.11
- Install the dependencies listed in `requirements.txt`. Using a [virtual environment](https://docs.python.org/3/library/venv.html) is strongly recommended.

```shell
pip3 install -r requirements.txt
```

##### Start the integration

```shell
python3 intg-requests/driver.py
```

#### Docker container

For mDNS advertisement to work correctly, run the integration on the host network with `--net=host`. You can also configure the WebSocket listening port with `UC_INTEGRATION_HTTP_PORT`, the listening interface with `UC_INTEGRATION_INTERFACE`, and the log level with `UC_LOG_LEVEL`. See the Python integration library's [environment variable reference](https://github.com/unfoldedcircle/integration-python-library#environment-variables).

From the repository root, mount the current directory at `/usr/src/app`:

```shell
docker run --net=host --name 'ucr-integration-requests' -v "$PWD:/usr/src/app:rw" 'python:3.11' /usr/src/app/docker-entry.sh
```

## Build

Instead of downloading the integration archive from a release, you can build the distribution binary and `.tar.gz` archive yourself.

For Python-based integrations, Unfolded Circle recommends using `pyinstaller` to create a distribution binary that includes the Python runtime, required modules, and native libraries.

### Build distribution binary

Build the driver on the target architecture because `pyinstaller` does not support cross-compilation.

Avoid the `--onefile` option:

- Higher startup cost, since the wrapper binary must first extract the archive.
- Files are extracted to `/tmp`, which is an in-memory filesystem and reduces the memory available to integration drivers.

Use the `--onedir` option instead.

#### x86-64 Linux

On x86-64 Linux, use QEMU to emulate the aarch64 target platform:

```bash
sudo apt install qemu binfmt-support qemu-user-static
docker run --rm --privileged multiarch/qemu-user-static --reset -p yes
```

Run `pyinstaller`:

```shell
docker run --rm --name builder \
    --platform=aarch64 \
    --user=$(id -u):$(id -g) \
    -v "$PWD":/workspace \
    docker.io/unfoldedcircle/r2-pyinstaller:3.11.13-0.4.0  \
    bash -c \
      "cd /workspace && \
      python -m pip install -r requirements.txt && \
      pyinstaller --clean --onedir --name intg-requests --collect-all zeroconf intg-requests/driver.py"
```

#### aarch64 Linux / Mac

On an aarch64 host, run the build image directly for a faster build:

```shell
docker run --rm --name builder \
    --user=$(id -u):$(id -g) \
    -v "$PWD":/workspace \
    docker.io/unfoldedcircle/r2-pyinstaller:3.11.13-0.4.0  \
    bash -c \
      "cd /workspace && \
      python -m pip install -r requirements.txt && \
      pyinstaller --clean --onedir --name intg-requests --collect-all zeroconf intg-requests/driver.py"
```

### Create tar.gz archive

Create the `.tar.gz` archive for installation on the Remote. It contains the `driver.json` metadata file, the driver binary in `bin`, and the custom entity configuration in `config`.

```shell
mkdir -p artifacts/bin artifacts/config
mv dist/intg-requests/* artifacts/bin
mv artifacts/bin/intg-requests artifacts/bin/driver
cp driver.json artifacts/
cp custom_entities.yaml artifacts/config
tar czvf uc-intg-requests-aarch64.tar.gz -C artifacts .
rm -r dist build artifacts intg-requests.spec
```

## Versioning

This project follows [Semantic Versioning](https://semver.org/). See the repository's [tags and releases](/releases) for available versions.

## Changelog

Major changes are listed in the [changelog](CHANGELOG.md) and on the GitHub [releases page](/releases).

## Contributions

Contributions are welcome, including new features, work on code TODOs, and improvements to code quality or stability. First, check whether another branch already contains the change you have in mind. If not, fork the repository and open a pull request describing your changes.

## License

This project is licensed under the [GNU General Public License](https://choosealicense.com/licenses/gpl-3.0/). See the [LICENSE](LICENSE) file for details.
