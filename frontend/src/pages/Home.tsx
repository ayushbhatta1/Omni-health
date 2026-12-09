import { Box, Container, Heading, LinkBox, LinkOverlay, SimpleGrid, Stack, Text, useColorModeValue } from '@chakra-ui/react';
import { Link as RouterLink } from 'react-router-dom';

const modes = [
  ['image', 'Image', 'Submit a sample photo for image feature extraction.'],
  ['audio', 'Audio', 'Send a short recording through the audio pipeline.'],
  ['video', 'Video', 'Process a sample clip with the video analyzer.'],
  ['text', 'Text', 'Enter a fictional symptom description.'],
];

export function Home() {
  const surface = useColorModeValue('white', 'gray.800');
  return (
    <Container maxW="4xl" py={{ base: 7, md: 14 }}>
      <Stack spacing={8}>
        <Box borderLeftWidth="4px" borderColor="teal.500" pl={5}>
          <Heading as="h1" mb={3}>Multimodal analysis lab</Heading>
          <Text maxW="60ch">Explore four experimental pipelines with synthetic or de-identified inputs. These models have no established clinical accuracy.</Text>
        </Box>
        <SimpleGrid columns={{ base: 1, md: 2 }} spacing={4}>
          {modes.map(([type, title, detail]) => (
            <LinkBox as="article" key={type} bg={surface} borderWidth="1px" borderRadius="lg" p={6} _hover={{ borderColor: 'teal.500' }}>
              <Heading as="h2" size="md" mb={2}><LinkOverlay as={RouterLink} to={'/analysis?type=' + type}>{title}</LinkOverlay></Heading>
              <Text>{detail}</Text>
            </LinkBox>
          ))}
        </SimpleGrid>
      </Stack>
    </Container>
  );
}
