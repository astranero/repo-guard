---
title: "Ensure Architecture Rules with ArchUnit"
type: source
created: "2026-07-30T09:21:47.052183"
source: "https://medium.com/@steell0815/ensure-architecture-rules-with-archunit-8bcc081b94d5"
word_count: 753
tags: [research-source, web]
anchor_id: "dd861ff44"
---
[![Image 1: Stefan Ellersdorfer](https://miro.medium.com/v2/resize:fill:64:64/1*e3Mlf_k_RgPFzIlyhbAEuA.png)](https://medium.com/@steell0815?source=post_page---byline--8bcc081b94d5---------------------------------------)

3 min read

Jun 29, 2025

--

## Introduction

Software architecture is a key factor in creating successful and maintainable systems. For Java applications managed with Maven, architectural integrity is often enforced by maintaining a clear dependency structure. Tools like the **maven-dependency-plugin** and **maven-enforcer-plugin** can help control dependencies and scopes effectively.

But there’s an even better, or more precise way: **ArchUnit** lets you unit test your application’s architecture — ensuring architectural rules are always followed. In this article, we’ll see how to use ArchUnit to improve your Java project’s robustness and avoid architectural drift.

## What is ArchUnit?

ArchUnit is a library that allows you to write unit tests for your application’s architecture. It can:

*   Check dependencies between packages and classes
*   Detect dependency cycles
*   Enforce custom architectural rules

ArchUnit inspects your bytecode to perform these checks.

There’s also a port available for C# users.

## Getting Started: Example with JUnit 5

We’ll use ArchUnit version 1.4.1 (released May 07, 2025) in a Maven project with JUnit 5.

### Add Dependencies

Add these dependencies to your Maven `pom.xml`:

<dependency>

 <groupId>com.tngtech.archunit</groupId>

 <artifactId>archunit-junit5</artifactId>

 <scope>test</scope>

</dependency>

<dependency>

 <groupId>com.tngtech.archunit</groupId>

 <artifactId>archunit</artifactId>

 <scope>test</scope>

</dependency>
Once added, you can run ArchUnit tests with JUnit 5.

JUnit 4 and other Java test frameworks are also supported, but JUnit 5 and 4 have specific extensions to reduce boilerplate and improve test performance.

For more details, check out the [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html#_introduction).

## Beyond Built-In Checks: Custom Architecture Rules

ArchUnit provides many built-in checks, but you can also define your own. Let’s explore a common use case: **enforcing correct polymorphism in REST API request objects**.

## Use Case: Verifying Polymorphism in a REST API

In Java applications exposing REST APIs, controllers often consume and produce JSON objects. Polymorphism is often used, where different request types implement a common interface.

Serialization frameworks like FasterXML’s ObjectMapper or JsonMapper (commonly used with Spring) require the interface to be annotated with `@JsonSubTypes`, listing all possible implementing classes.

**Example:**

java@JsonSubTypes({

 @JsonSubTypes.Type(value = StartCommand.class),

 @JsonSubTypes.Type(value = AddressCommand.class),

 @JsonSubTypes.Type(value = PersonCommand.class),

 @JsonSubTypes.Type(value = TermsCommand.class),

})

public interface CaseCommand {

}
All implementations of `CaseCommand` must be listed in the `@JsonSubTypes`annotation.

### Automating Verification with ArchUnit

To ensure all `CaseCommand` implementations are listed correctly, you can use a custom **ArchCondition**:

@AnalyzeClasses(packagesOf = {

 StartCommand.class,

 CaseCommand.class})

public class ArchitectureTest {

 /*

 * one simple GivenClassesConjunction to enlist all classes that should be

 * defined as @JsonSubTypes.Type in CaseCommand interface.

 */

 private static final GivenClassesConjunction COMMAND_SUBTYPE_CLASSES = classes()

 .that().resideInAPackage("..some.command..")

 .and()

 .haveSimpleNameEndingWith("Command");
// Commands must be annotated with @JsonTypeInfo

 @ArchTest

 public static final ArchRule COMMANDS_MUST_CONTAIN_JSONTYPEINFO_RULE =

 COMMAND_SUBTYPE_CLASSES

 .should()

 .beAnnotatedWith(JsonTypeInfo.class);

// Commands must implement the CaseCommand interface

 @ArchTest

 public static final ArchRule COMMANDS_MUST_CONTAIN_JSONTYPEINFO_RULE =

 COMMAND_SUBTYPE_CLASSES

 .should()

 .implement(CaseCommand.class);

// An arch test utilizing a custom ArchCondition

 @ArchTest

 public static final ArchRule CASE_COMMANDS_MUST_HAVE_JSONSUBTYPES_ANNOTATION =

 COMMAND_SUBTYPE_CLASSES.should(beDeclaredSubTypeInCaseCommand());

// Custom ArchCondition to have access to the class to be checked

 // an implementor of CaseCommand

 private static ArchCondition<JavaClass> beDeclaredSubTypeInCaseCommand() {

 return new ArchCondition<>("must be a declared sub type in CaseCommand.") {

 @Override

 public void check(final JavaClass javaClass,

 final ConditionEvents conditionEvents) {

 theClass(CaseCommand.class)

 .should()

 .beAnnotatedWith(JsonSubTypes.class)

 .andShould(haveJsonSubTypes(javaClass, conditionEvents));

 }

 };

 }

// Custom ArchCondition to reflect on CaseCommand interface

 // and check for implementor in array of @JsonSubTypes.Type

 private static ArchCondition<JavaClass> haveJsonSubTypes(

 final JavaClass requestClass,

 final ConditionEvents conditionEvents) {

 JsonSubTypes jsonSubTypes = CaseCommand.class.getAnnotation(

 JsonSubTypes.class);

 boolean subTypeFound = false;

 for (JsonSubTypes.Type jsonSubType : jsonSubTypes.value()) {

 if (requestClass.getName().equals(jsonSubType.value()

 .getCanonicalName())) {

 subTypeFound = true;

 break;

 }

 }

 if (!subTypeFound) {

 conditionEvents.add(violated(requestClass,

 String.format("%s is missing in sub type declaration.",

 requestClass.getName())));

 }

 return new ArchCondition<>("haveJsonSubTypes: " + requestClass.getName()) {

 @Override

 public void check(final JavaClass javaClass,

 final ConditionEvents conditionEvents) {

 // This is not called, it's just to fulfil the contract

 }

 };

 }

}

### What Happens If You Forget a Subtype?

If you add a new implementation (e.g., `ContractCommand`) but forget to list it in the `@JsonSubTypes`, the test will fail:

java.lang.AssertionError: Architecture Violation [Priority: MEDIUM] -

 Rule 'classes that reside in a package '..some.command..' and

 have simple name ending with 'Command' should must be a declared

 sub type in CaseCommand.' was violated (1 times):

some.command.ContractCommand is missing in sub type declaration.
Without ArchUnit, you might only discover this issue in integration tests (e.g., with MockMvc/WebTestClient) or, worse, after deployment.

## Conclusion

ArchUnit lets you **automate the enforcement of architectural rules**, including verifying correct use of polymorphism in JSON serialization. Integrating ArchUnit into your CI/CD pipeline strengthens your architecture, improves maintainability, and reduces long-term costs.

Adopting ArchUnit is easy — and the benefits to code quality and reliability are substantial.