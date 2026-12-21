import type { QueryParamStyle, QuerySerializer, QueryStyle } from "../serializers.ts";
import {
    baseContentType,
    encodeComponent,
    isJsonMediaType,
    isRecord,
    jsonReplacer,
    notNullish,
    serializeDefaultQueryParam,
    toValue,
} from "../serializers.ts";

const queryDelimiters: Record<QueryStyle, string> = { form: ",", spaceDelimited: "%20", pipeDelimited: "%7C", deepObject: "," };

// `allowReserved` keeps reserved characters and percent-encoded triples, but `#`, `&`, and `+` would end the query or change a form value.
function encodeReserved(value: unknown): string {
    return encodeURI(toValue(value))
        .replace(/%25([0-9A-Fa-f]{2})/g, "%$1")
        .replace(/[#&+]/g, encodeURIComponent);
}

// OpenAPI defaults `explode` to false for the delimited styles. A deepObject array of scalars, which OpenAPI leaves undefined, keeps repeating its key.
function defaultExplode(options: QueryParamStyle): boolean {
    return options.style !== "spaceDelimited" && options.style !== "pipeDelimited";
}

function serializeDeepObject({ key, value, encode }: { key: string; value: unknown; encode: (value: unknown) => string }): Array<string> {
    if (value === undefined || value === null) return [];
    if (Array.isArray(value)) return value.flatMap((item, index) => serializeDeepObject({ key: `${key}[${index}]`, value: item, encode }));
    if (isRecord(value)) {
        return Object.entries(value)
            .filter(([, item]) => notNullish(item))
            .flatMap(([prop, item]) => serializeDeepObject({ key: `${key}[${prop}]`, value: item, encode }));
    }
    return [`${encode(key)}=${encode(value)}`];
}

function serializeStyledQueryArray({
    key,
    value,
    options,
    encode,
}: {
    key: string;
    value: Array<unknown>;
    options: QueryParamStyle;
    encode: (value: unknown) => string;
}): Array<string> {
    const items = value.filter(notNullish);
    if (options.explode ?? defaultExplode(options)) return items.map((item) => `${encode(key)}=${encode(item)}`);
    return [`${encode(key)}=${items.map(encode).join(queryDelimiters[options.style ?? "form"])}`];
}

function serializeStyledQueryObject({
    key,
    value,
    options,
    encode,
}: {
    key: string;
    value: Record<string, unknown>;
    options: QueryParamStyle;
    encode: (value: unknown) => string;
}): Array<string> {
    if ((options.style ?? "form") === "deepObject") return serializeDeepObject({ key, value, encode });
    const entries = Object.entries(value).filter(([, item]) => notNullish(item));
    if (options.explode ?? defaultExplode(options)) return entries.map(([prop, item]) => `${encode(prop)}=${encode(item)}`);
    return [
        `${encode(key)}=${entries
            .flatMap(([prop, item]) => [prop, item])
            .map(encode)
            .join(queryDelimiters[options.style ?? "form"])}`,
    ];
}

/**
 * One query parameter or form field with its OpenAPI style, as encoded pairs.
 */
export function serializeStyledQueryParam({ key, value, options }: { key: string; value: unknown; options: QueryParamStyle }): Array<string> {
    if (value === undefined || value === null) return [];
    const encode = options.allowReserved ? encodeReserved : encodeComponent;
    // OpenAPI leaves arrays under deepObject undefined. Objects in one are indexed, `items[0][price]=p`, as nested arrays are.
    if (Array.isArray(value) && options.style === "deepObject" && value.some(isRecord)) return serializeDeepObject({ key, value, encode });
    if (Array.isArray(value)) return serializeStyledQueryArray({ key, value, options, encode });
    if (isRecord(value)) return serializeStyledQueryObject({ key, value, options, encode });
    return [`${encode(key)}=${encode(value)}`];
}

/**
 * The query serializer for a spec with styled query parameters: an OpenAPI style, `allowReserved` or a JSON content
 * type. Without a style entry, arrays repeat their key and objects use `form` with explode.
 */
export const serializeStyledQuery: QuerySerializer = (params, options) => {
    const parts: Array<string> = [];
    for (const [key, value] of Object.entries(params)) {
        const paramOptions = options?.[key];
        if (notNullish(value) && isJsonMediaType(paramOptions?.contentType)) {
            const json = encodeComponent(JSON.stringify(value, jsonReplacer));
            parts.push(paramOptions?.querystring ? json : `${encodeComponent(key)}=${json}`);
            continue;
        }
        // A string querystring is already in its media type, so it only needs percent-encoding, which form-urlencoded has.
        if (paramOptions?.querystring && typeof value === "string") {
            parts.push(baseContentType(paramOptions.contentType) === "application/x-www-form-urlencoded" ? value : encodeComponent(value));
            continue;
        }
        const styled = paramOptions ?? (isRecord(value) ? {} : undefined);
        // `URLSearchParams` writes a space as `+`, form encoding for bodies. A query follows RFC 6570, as a styled one does: `%20`.
        parts.push(
            ...(styled
                ? serializeStyledQueryParam({ key, value, options: styled })
                : serializeDefaultQueryParam(key, value).map((part) => part.replaceAll("+", "%20"))),
        );
    }
    return parts.join("&");
};
