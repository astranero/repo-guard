---
title: "Maven Integration"
type: source
created: "2026-07-30T09:21:36.488651"
source: "https://deepwiki.com/TNG/ArchUnit/5.2-maven-integration"
word_count: 695
tags: [research-source, web]
anchor_id: "d4cd6c0bf"
---
Relevant source files
*   [archunit-3rd-party-test/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-3rd-party-test/build.gradle)
*   [archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/InterfaceRulesTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/InterfaceRulesTest.java)
*   [archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/RestrictNumberOfClassesWithACertainPropertyTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/RestrictNumberOfClassesWithACertainPropertyTest.java)
*   [archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/RuleLibraryTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/RuleLibraryTest.java)
*   [archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/RuleSetsTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/RuleSetsTest.java)
*   [archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/SingleClassTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/SingleClassTest.java)
*   [archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/ThirdPartyRulesTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit4/src/test/java/com/tngtech/archunit/exampletest/junit4/ThirdPartyRulesTest.java)
*   [archunit-example/example-junit5/src/test/java/com/tngtech/archunit/exampletest/junit5/InterfaceRulesTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit5/src/test/java/com/tngtech/archunit/exampletest/junit5/InterfaceRulesTest.java)
*   [archunit-example/example-junit5/src/test/java/com/tngtech/archunit/exampletest/junit5/NamingConventionTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit5/src/test/java/com/tngtech/archunit/exampletest/junit5/NamingConventionTest.java)
*   [archunit-example/example-junit5/src/test/java/com/tngtech/archunit/exampletest/junit5/RestrictNumberOfClassesWithACertainPropertyTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-junit5/src/test/java/com/tngtech/archunit/exampletest/junit5/RestrictNumberOfClassesWithACertainPropertyTest.java)
*   [archunit-example/example-plain/src/test/java/com/tngtech/archunit/exampletest/InterfaceRulesTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-example/example-plain/src/test/java/com/tngtech/archunit/exampletest/InterfaceRulesTest.java)
*   [archunit-junit/junit5/aggregator/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-junit/junit5/aggregator/build.gradle)
*   [archunit-maven-test/.mvn/wrapper/maven-wrapper.jar](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/.mvn/wrapper/maven-wrapper.jar)
*   [archunit-maven-test/.mvn/wrapper/maven-wrapper.properties](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/.mvn/wrapper/maven-wrapper.properties)
*   [archunit-maven-test/build.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/build.gradle)
*   [archunit-maven-test/mvnw](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/mvnw)
*   [archunit-maven-test/mvnw.cmd](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/mvnw.cmd)
*   [archunit-maven-test/pom.xml.template](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/pom.xml.template)
*   [archunit-maven-test/verification/TestResultTest.java](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/verification/TestResultTest.java)
*   [build-steps/release/archunit-examples-utils.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/archunit-examples-utils.gradle)
*   [build-steps/release/process-utils.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/process-utils.gradle)
*   [build-steps/release/publish-docs.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/publish-docs.gradle)
*   [build-steps/release/test-release.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/test-release.gradle)
*   [build-steps/release/update-examples.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/update-examples.gradle)
*   [build-steps/release/update-website.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/update-website.gradle)
*   [build-steps/release/vcs-utils.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/vcs-utils.gradle)
*   [buildSrc/src/main/groovy/archunit.java-examples-conventions.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-examples-conventions.gradle)
*   [buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle)
*   [docs/_posts/2018-08-19-release-v0.9.0.markdown](https://github.com/TNG/ArchUnit/blob/cf83540f/docs/_posts/2018-08-19-release-v0.9.0.markdown?plain=1)
*   [gradle/example-libs.versions.toml](https://github.com/TNG/ArchUnit/blob/cf83540f/gradle/example-libs.versions.toml)
*   [settings.gradle](https://github.com/TNG/ArchUnit/blob/cf83540f/settings.gradle)

This page details how ArchUnit integrates with Maven projects. It covers the `archunit-maven-test` module used for validating Maven artifacts, the `pom.xml.template` used for integration testing, and how Maven is utilized during the release process to ensure artifact integrity.

## Overview of Maven Integration Testing

ArchUnit includes a specialized module, `archunit-maven-test`, designed to verify that the produced Maven artifacts (JARs and POMs) work correctly in a real Maven environment. This module does not contain static Java code but rather templates and scripts to generate and execute Maven projects dynamically during the build.

### Maven Artifact Validation Flow

The following diagram illustrates how the `archunit-maven-test` module validates ArchUnit artifacts by generating a temporary Maven project and executing rules against it.

Sources: [archunit-maven-test/build.gradle 88-109](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/build.gradle#L88-L109)[archunit-maven-test/build.gradle 112-170](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/build.gradle#L112-L170)

## The Maven Test Module Structure

The `archunit-maven-test` module uses a `pom.xml.template` to create a test environment that mimics a consumer's project.

### POM Template Configuration

The `pom.xml.template` contains placeholders like `#{archunit.version}` and `#{archunitTestArtifact}` which are replaced by the Gradle task `prepareMavenTest` based on the current build context.

| Placeholder | Description |
| --- | --- |
| `#{archunit.version}` | The version of ArchUnit currently being built. |
| `#{archunitTestArtifact}` | The specific artifact under test (e.g., `archunit`, `archunit-junit4`). |
| `#{repositories}` | Dynamic repository tags for snapshot or release repositories. |
| `#{surefireExampleConfiguration}` | Specific configuration for the Maven Surefire Plugin. |

Sources: [archunit-maven-test/pom.xml.template 1-65](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/pom.xml.template#L1-L65)[archunit-maven-test/build.gradle 121-138](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/build.gradle#L121-L138)

### Test Execution Profiles

The generated `pom.xml` defines two primary profiles for the validation lifecycle:

1.   **`execute-rules`**: Runs the ArchUnit tests. It sets `maven.test.failure.ignore` to `true` because the tests are _expected_ to fail (to verify violation reporting).
2.   **`verify-rules`**: Executes `TestResultTest`. This test parses the XML reports generated in the previous step to ensure the expected architectural violations were caught.

Sources: [archunit-maven-test/pom.xml.template 12-43](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/pom.xml.template#L12-L43)[archunit-maven-test/build.gradle 163-169](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/build.gradle#L163-L169)

## Verification Logic: TestResultTest

The class `TestResultTest` is the core of the Maven integration verification. It ensures that the Maven execution produced exactly the expected failures.

### Key Components of TestResultTest

Sources: [archunit-maven-test/verification/TestResultTest.java 36-46](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/verification/TestResultTest.java#L36-L46)[archunit-maven-test/verification/TestResultTest.java 64-67](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/verification/TestResultTest.java#L64-L67)[archunit-maven-test/verification/TestResultTest.java 111-114](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/verification/TestResultTest.java#L111-L114)

*   **`GivenTestClasses`**: Scans the source directory to identify all ArchUnit test methods and fields that _should_ have executed and failed. [archunit-maven-test/verification/TestResultTest.java 64-109](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/verification/TestResultTest.java#L64-L109)
*   **`ImportedTestResults`**: Uses the `JOOX` library to parse Maven Surefire XML reports (found in `target/surefire-reports`) and extracts failed test cases. [archunit-maven-test/verification/TestResultTest.java 111-137](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/verification/TestResultTest.java#L111-L137)
*   **Assertion**: The `assertMatchWith` method performs a symmetric difference check between expected failures and actual reported failures. [archunit-maven-test/verification/TestResultTest.java 149-164](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-maven-test/verification/TestResultTest.java#L149-L164)

## Release Validation and Artifact Consistency

During the release process, ArchUnit uses Maven-related checks to ensure that the artifacts uploaded to Maven Central are consistent and follow the expected structure.

### Artifact Integrity Checks

The `archunit.java-release-check-conventions.gradle` plugin defines tasks to validate uploaded artifacts:

*   **`checkUploadedArtifacts`**: Downloads the uploaded POM, JAR, sources, and Javadoc from the staging repository. [buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle 39-57](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle#L39-L57)
*   **`checkPom`**: Compares the uploaded `pom.xml` against a local expected template (found in `release_check/*.pom`) to ensure no dependencies or metadata were corrupted during the upload. [buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle 62-78](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle#L62-L78)
*   **`ensureReleaseCheckUpToDate`**: Validates that the dependencies declared in the release-check POMs match the versions defined in the Gradle version catalog (`libs`). [buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle 10-32](https://github.com/TNG/ArchUnit/blob/cf83540f/buildSrc/src/main/groovy/archunit.java-release-check-conventions.gradle#L10-L32)

### Example Project Integration

As part of the `testRelease` task, ArchUnit clones the `ArchUnit-Examples` repository, updates its `build.gradle` or `pom.xml` to point to the newly staged version, and runs the tests to ensure backward compatibility and project health before final release. Sources: [build-steps/release/test-release.gradle 4-63](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/test-release.gradle#L4-L63)[build-steps/release/archunit-examples-utils.gradle 3-14](https://github.com/TNG/ArchUnit/blob/cf83540f/build-steps/release/archunit-examples-utils.gradle#L3-L14)

## Maven Dependency Structure

When using ArchUnit in a standard Maven project, the following artifacts are available:

| Artifact ID | Purpose |
| --- | --- |
| `archunit` | Core library for plain Java/Maven projects. |
| `archunit-junit4` | Integration for JUnit 4 projects. |
| `archunit-junit5` | Aggregator for JUnit 5 (API + Engine). |
| `archunit-junit5-api` | Only the API for JUnit 5 tests. |
| `archunit-junit5-engine` | The `TestEngine` implementation for JUnit 5. |

Sources: [settings.gradle 7-9](https://github.com/TNG/ArchUnit/blob/cf83540f/settings.gradle#L7-L9)[archunit-junit/junit5/aggregator/build.gradle 9-12](https://github.com/TNG/ArchUnit/blob/cf83540f/archunit-junit/junit5/aggregator/build.gradle#L9-L12)