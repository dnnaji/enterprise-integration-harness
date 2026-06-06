public isolated function toGreetingIntent(GreetingRequest request) returns GreetingIntent {
    return {
        name: request.name.trim(),
        tone: request.tone.toLowerAscii(),
        locale: request.locale.toLowerAscii(),
        idempotencyKey: request["idempotencyKey"]
    };
}
