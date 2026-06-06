import ballerina/test;

@test:Config {}
function testFormalToneRoutesToFormalGreeting() {
    GreetingOutcome outcome = routeGreeting({
        name: "World",
        tone: "formal"
    });

    test:assertEquals(outcome.route, "formal", "Formal tone should use the formal route");
    test:assertEquals(outcome.message, "Hello, World.");
}
