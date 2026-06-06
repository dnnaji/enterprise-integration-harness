public isolated function routeGreeting(GreetingIntent intent) returns GreetingOutcome {
    string route = routeFromTone(intent.tone);
    return {
        route,
        message: messageForRoute(route, intent.name)
    };
}

public isolated function executeGreetingFlow(GreetingRequest request) returns GreetingOutcome {
    GreetingIntent intent = toGreetingIntent(request);
    return routeGreeting(intent);
}
