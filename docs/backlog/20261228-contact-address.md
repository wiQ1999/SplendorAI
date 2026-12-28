# Give visitors an address to write to

ID: 20261228-contact-address · Status: szkic

Visitors of the [public app](../decisions/20261223-public-hosting.md) have no way to report a problem or ask a question.

- Create an address in the domain and forward it to Gmail with [Cloudflare Email Routing](https://developers.cloudflare.com/email-service/configuration/email-routing-addresses/), which is free.
- Show the address in the app, for example on [the start screen](20261228-start-screen.md).
- Answering from the same address needs a server that sends mail, together with SPF, DKIM and DMARC records. Without it, answers come from the Gmail address.

**To decide:** one address for this app, such as `splendor@`, or a general one for all projects, such as `kontakt@`. A general one is enough while there is one public project.
