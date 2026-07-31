---
title: "Build and CI/CD Infrastructure"
type: source
created: "2026-07-30T09:21:32.879422"
source: "https://deepwiki.com/TNG/ArchUnit/4-build-and-cicd-infrastructure"
word_count: 559
tags: [research-source, web]
anchor_id: "dcbd7a13a"
---
Relevant source files
*   [.github/workflows/build.yml](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/build.yml)
*   [.github/workflows/check-dependencies.yml](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/check-dependencies.yml)
*   [.github/workflows/update-gradle-wrapper.yml](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/update-gradle-wrapper.yml)
*   [archunit-integration-test/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-integration-test/build.gradle)
*   [archunit-junit/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-junit/build.gradle)
*   [archunit-junit/junit4/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-junit/junit4/build.gradle)
*   [archunit-junit/junit5/api/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-junit/junit5/api/build.gradle)
*   [archunit-junit/junit5/engine-api/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-junit/junit5/engine-api/build.gradle)
*   [archunit-junit/junit5/engine/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-junit/junit5/engine/build.gradle)
*   [archunit/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle)
*   [build-steps/build-steps.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/build-steps.gradle)
*   [build-steps/dependency-updates/dependency-updates.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/dependency-updates/dependency-updates.gradle)
*   [build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle)
*   [buildSrc/src/main/groovy/archunit.java-conventions.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-conventions.gradle)
*   [buildSrc/src/main/groovy/archunit.java-release-conventions.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-release-conventions.gradle)
*   [buildSrc/src/main/groovy/archunit.java-testing-conventions.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-testing-conventions.gradle)
*   [buildSrc/src/main/groovy/archunit.java-version-conventions.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-version-conventions.gradle)
*   [buildSrc/src/main/groovy/archunit.license-conventions.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.license-conventions.gradle)

This document describes the build configuration, continuous integration/continuous deployment (CI/CD) workflows, and release process used by the ArchUnit project. It covers how the project is structured, built, tested, and deployed.

## 1. Project Structure

ArchUnit is organized as a multi-module Gradle project. The build configuration distinguishes between production projects (those published as libraries) and test/example projects.

Sources:

*   [build.gradle 61-68](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle#L61-L68)
*   [archunit-integration-test/build.gradle 12-21](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-integration-test/build.gradle#L12-L21)

For more details on module configuration, see [Gradle Configuration](https://deepwiki.com/TNG/ArchUnit/4.1-gradle-configuration).

## 2. Gradle Build System

ArchUnit uses Gradle with custom convention plugins located in `buildSrc`. The root `build.gradle` acts as the orchestrator, applying logic from `build-steps/build-steps.gradle`.

### 2.1 Key Build Components

| Component | Purpose |
| --- | --- |
| `archunit.base-conventions` | Base plugin for all modules [build.gradle 2](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle#L2-L2) |
| `archunit.java-release-conventions` | Applied to modules intended for Maven Central [archunit/build.gradle 2](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L2-L2) |
| `shadowJar` | Handles dependency relocation to avoid classpath conflicts [archunit/build.gradle 24-30](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L24-L30) |
| `build-steps/build-steps.gradle` | Entry point for CI, release, and update logic [build.gradle 86](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle#L86-L86) |

Sources:

*   [build.gradle 1-8](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle#L1-L8)
*   [build-steps/build-steps.gradle 1-9](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/build-steps.gradle#L1-L9)
*   [archunit/build.gradle 1-3](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L1-L3)

### 2.2 Java Version Management

The build infrastructure manages a range of supported Java versions. It defaults to Java 21 for the build environment while supporting execution back to Java 8.

Sources:

*   [build.gradle 48-53](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle#L48-L53)
*   [.github/workflows/build.yml 11](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/build.yml#L11-L11)

For details on toolchain management, see [Gradle Configuration](https://deepwiki.com/TNG/ArchUnit/4.1-gradle-configuration).

## 3. CI/CD with GitHub Actions

ArchUnit utilizes GitHub Actions for automated testing across operating systems and Java versions, as well as dependency monitoring.

### 3.1 Build and Matrix Testing

The primary CI workflow (`build.yml`) executes a matrix of tests across `ubuntu-latest`, `macos-latest`, and `windows-latest` using multiple JDKs.

Sources:

*   [.github/workflows/build.yml 1-100](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/build.yml#L1-L100)
*   [.github/workflows/build.yml 28-37](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/build.yml#L28-L37)

For detailed workflow steps, see [CI/CD Workflows](https://deepwiki.com/TNG/ArchUnit/4.2-cicd-workflows).

### 3.2 Automated Dependency Monitoring

A specific workflow monitors the `ASM` library for updates. If a new version is detected via `checkDependencyUpdates`, it automatically creates or updates a GitHub issue.

Sources:

*   [.github/workflows/check-dependencies.yml 8-25](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/check-dependencies.yml#L8-L25)
*   [.github/workflows/check-dependencies.yml 82-95](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/check-dependencies.yml#L82-L95)

## 4. Release Process

The release process is partially automated via scripts and Gradle tasks to ensure consistency when publishing to Maven Central.

### 4.1 Release Infrastructure

| Script/Task | Role |
| --- | --- |
| `publish.gradle` | Configures Maven publications and signing [build-steps/build-steps.gradle 3](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/build-steps.gradle#L3-L3) |
| `shadowJar` | Relocates `ASM` and `Guava` to `com.tngtech.archunit.thirdparty`[build.gradle 33-35](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle#L33-L35) |
| `publishToMavenLocal` | Used during CI to verify artifacts before integration tests [.github/workflows/build.yml 132](https://github.com/TNG/ArchUnit/blob/cf83540f/.github/workflows/build.yml#L132-L132) |

### 4.2 Dependency Relocation (Shadowing)

To prevent version conflicts for consumers, ArchUnit "shadows" its internal dependencies.

Sources:

*   [build.gradle 33-35](https://github.com/TNG/ArchUnit/blob/cf83540f/build.gradle#L33-L35)
*   [archunit/build.gradle 32-34](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L32-L34)
*   [archunit/build.gradle 9-10](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L9-L10)

For the full release checklist and publishing details, see [Release Process](https://deepwiki.com/TNG/ArchUnit/4.3-release-process).

## 5. Multi-JDK Source Sets

The `archunit` core module contains specialized source sets to handle features available only in newer Java versions (e.g., Module system support in JDK 9+).

*   **jdk9main**: Contains code for Java Module System support [archunit/build.gradle 58-63](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L58-L63)
*   **jdk9test / jdk16test**: Specific test suites for newer JDK features [archunit/build.gradle 64-77](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L64-L77)

Sources:

*   [archunit/build.gradle 54-57](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L54-L57)
*   [archunit/build.gradle 109-121](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit/build.gradle#L109-L121)

* * *

**Child Pages:**

*   [Gradle Configuration](https://deepwiki.com/TNG/ArchUnit/4.1-gradle-configuration) — Detailed module and plugin configuration.
*   [CI/CD Workflows](https://deepwiki.com/TNG/ArchUnit/4.2-cicd-workflows) — GitHub Actions pipeline details.
*   [Release Process](https://deepwiki.com/TNG/ArchUnit/4.3-release-process) — Publishing and versioning procedures.