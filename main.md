# OpenVelo

OpenVelo is an open-source interactive TUI (terminal user interface) for virtual cycling.

<br />

Zwift sucks. TrainerRoad is not worth $200. we can do this better. OpenVelo will not give you a 400W FTP but it will make you feel like you do. My goal with this project is to get you working out with any device. even a Rasberry Pi. We live in the vibecode era. everyone is in ther terminals why shouldnt your workout bet there?

<br />

OpenVelo is written in python....

<br />

TODO write in rust

<br />

Features

* Workout plans saved in easy to read/edit JSON configs.
* Integration with all standard bluetooth devices
* virtual shifting / virtual gradient
* Load a real live route and simulate the gradient with a .gpx file
* save workouts to local and push to strava
* ERG mode
* configable dashboard
* no subscriptions / no AI

<br />

<br />

***

<br />

## OS system Compatibility

* Arch Linux
* Alpine Linux
* Ubunto Debian
* MacOS

<br />

<br />

## install

(NOTE ALL OF THESE ARE PLACEHOLDERS FOR RN)

<br />

Universal (Macos /Linux )

```
curl -sSL https://raw.githubusercontent.com/openvelo/openvelo | bash
```

<br />

### Macos

```
brew install openVelo
```

<br />

Linux

<br />

***

## Using OpenVelo

<br />

### Step 1. Config

<br />

open \~/.config/open-velo

<br />

TODO: add config stuff here.

<br />

some things that can be configed.

* your FTP setting
* FTP Zones
* Dashboard layout

  * Dashboard is split into 3 panes by default. on the left is workout info, time, time to finish, time of day. if in a structured workout shows upcoming intervals. and the ave/normalized over the previous intervals vs the target the middle is current effort data including watts (with 3s rolling ave as defaul) heart rate cadence. the right is workout overall stats. including time in zones, power curve, average power, normaalized power. peak 1,5,20 min normalized power.
  * Below the dashboard is a progress line. if you load in a real GPX it turns into an elevation map and charts progress
* Strave API connection to upload data
* where to save data too.

<br />

### Step 2. Connect to devices.

self explanitory??

<br />

<br />

### Step 3. Ride

<br />

Choose either free-ride or workout. workout takes an existing workout or one of 5 pre-built ones.

<br />

<br />

<br />

### Step 4. Save/Review

gives ride stats

<br />

<br />
